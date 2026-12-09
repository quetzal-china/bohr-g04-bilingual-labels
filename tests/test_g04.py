"""End-to-end and regression tests for G04 skill scripts (zero cv2)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "skill" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_edit_plan  # noqa: E402
import inspect_g04  # noqa: E402
import patch_label_pil  # noqa: E402
import verify_g04  # noqa: E402
import write_g04_outputs  # noqa: E402


def _make_synthetic_diagram(path: Path, labels: list[tuple[tuple[int, int, int, int], str]], size=(800, 500)) -> None:
    """Create a realistic synthetic scientific flowchart PNG with boxes, arrows, and text labels."""
    img = Image.new("RGB", size, (250, 251, 253))
    draw = ImageDraw.Draw(img)

    # Draw decorative header bar & flowchart boxes so global structure is rich
    draw.rectangle([20, 15, size[0] - 20, 75], fill=(232, 240, 252), outline=(45, 90, 160), width=2)
    draw.rectangle([40, 120, 250, 220], fill=(240, 248, 242), outline=(46, 125, 50), width=2)
    draw.rectangle([300, 120, 520, 220], fill=(255, 246, 232), outline=(210, 120, 30), width=2)
    draw.rectangle([570, 120, 760, 220], fill=(245, 238, 252), outline=(110, 60, 170), width=2)
    draw.rectangle([160, 300, 640, 440], fill=(244, 246, 250), outline=(70, 90, 120), width=2)

    # Arrows
    draw.line([(250, 170), (300, 170)], fill=(40, 40, 40), width=3)
    draw.line([(520, 170), (570, 170)], fill=(40, 40, 40), width=3)
    draw.line([(410, 220), (410, 300)], fill=(40, 40, 40), width=3)

    for bbox, text in labels:
        x0, y0, x1, y1 = bbox
        draw.text((x0 + 6, y0 + 8), text, fill=(20, 24, 30))

    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")


def _write_case_fixture(
    case_dir: Path,
    case_id: str,
    title: str,
    task_md: str,
    capability_scope: dict,
    font_rules: dict,
    labels: list[tuple[tuple[int, int, int, int], str]],
    terms: dict | None = None,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    out_root = output_dir or (case_dir / "output")
    case_dir.mkdir(parents=True, exist_ok=True)

    _make_synthetic_diagram(case_dir / "original.png", labels)
    (case_dir / "task.md").write_text(task_md, encoding="utf-8")
    (case_dir / "capability_scope.json").write_text(
        json.dumps(capability_scope, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (case_dir / "font_rules.json").write_text(
        json.dumps(font_rules, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    input_files = [
        {"path": "/input/capability_scope.json"},
        {"path": "/input/font_rules.json"},
        {"path": "/input/original.png"},
        {"path": "/input/task.md"},
    ]
    if terms is not None:
        (case_dir / "terms.json").write_text(
            json.dumps(terms, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        input_files.append({"path": "/input/terms.json"})

    case_json = {
        "case_id": case_id,
        "topic_id": "G04",
        "title": title,
        "task_file": "/input/task.md",
        "input_files": input_files,
        "output_contract": {
            "figure": {"type": "path", "required": True, "value": "figure.png"},
            "labels_check": {"type": "path", "required": True, "value": "labels_check.json"},
        },
        "output_root": str(out_root),
    }
    (case_dir / "case.json").write_text(json.dumps(case_json, ensure_ascii=False, indent=2), encoding="utf-8")
    return case_dir, out_root


def test_r01_targeted_typo_and_language_lock(tmp_path: Path):
    """G04-R01: MAPs->MMPs; Chinese task.md must NOT trigger EN->ZH translation."""
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-R01",
        case_id="G04-R01",
        title="RA 图 MAPs→MMPs 定点修正",
        task_md="请将图中关节炎症通路里的错误拼写 MAPs -> MMPs 修正，保持英文原版及其他图形完全不变。",
        capability_scope={"allowed": ["typo_fix"], "keep_english": True},
        font_rules={"latin_font": "Arial", "language": "English"},
        labels=[((60, 145, 220, 195), "MAPs activation"), ((320, 145, 500, 195), "Synovial inflammation")],
    )
    res_yaml = tmp_path / "resources.yaml"
    res_yaml.write_text("resources:\n  - name: gemini-image-edit\n    kind: image_edit\n", encoding="utf-8")

    inspect_rep = inspect_g04.inspect_case(case_dir, str(res_yaml))
    assert inspect_rep["case_id"] == "G04-R01"
    assert inspect_rep["image"]["width"] == 800
    assert len(inspect_rep["resources"]["image_edit_tools"]) == 1

    plan = build_edit_plan.build_plan(case_dir, inspect_report=inspect_rep)
    assert plan["scenario"] == "targeted_typo"
    assert plan["target_language"] == "en"
    assert "DO NOT translate" in plan["image_edit_prompt"]

    # Apply local patch and run full verification + output contract write
    out_fig = out_dir / "figure.png"
    patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [{"id": "E01", "action": "replace", "bbox": [55, 140, 235, 200], "text": "MMPs activation"}],
    )
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario=plan["scenario"])
    assert ver["status"] == "PASS", f"Verify failed: {ver}"
    assert ver["metrics"]["grid_corr"] >= 0.92
    assert len(ver["changed_regions"]) >= 1

    plan_path = tmp_path / "edit_plan.json"
    ver_path = tmp_path / "verify_report.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    ver_path.write_text(json.dumps(ver, ensure_ascii=False), encoding="utf-8")

    res = write_g04_outputs.write_outputs(
        case_json_path=case_dir / "case.json",
        output_dir=out_dir,
        edit_plan_path=plan_path,
        verify_report_path=ver_path,
        edit_method="patch_label_pil",
    )
    assert res["status"] == "OK"
    result_json = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result_json == {"case_id": "G04-R01", "figure": "figure.png", "labels_check": "labels_check.json"}
    labels_check = json.loads((out_dir / "labels_check.json").read_text(encoding="utf-8"))
    assert labels_check["case_id"] == "G04-R01"
    assert labels_check["target_language"] == "en"
    assert labels_check["pixel_audit"]["status"] == "PASS"
    # Without per-label VLM/OCR read-back override, all_verified MUST truthfully be False
    assert labels_check["all_verified"] is False
    assert labels_check["verified_count"] == 0
    assert labels_check["total_labels"] >= 1
    assert labels_check["labels"][0]["verification_method"] == "pixel_audit_only"


def test_r02_glossary_translate_to_zh(tmp_path: Path):
    """G04-R02: Algorithm flowchart converted to Chinese using confirmed terms.json."""
    terms = {
        "mappings": {
            "Feature Extraction": "特征提取",
            "Graph Fusion": "图融合",
            "Classifier": "分类器",
        }
    }
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-R02",
        case_id="G04-R02",
        title="算法流程图按确认词表转中文",
        task_md="请严格按照 terms.json 中已确认的词表，将算法流程图中的英文标签转为中文，保持图形结构不变。",
        capability_scope={"target_language": "zh", "strict_glossary": True},
        font_rules={"cjk_font": "Noto Sans CJK SC", "latin_font": "Arial"},
        labels=[
            ((55, 145, 235, 195), "Feature Extraction"),
            ((315, 145, 505, 195), "Graph Fusion"),
            ((585, 145, 745, 195), "Classifier"),
        ],
        terms=terms,
    )
    inspect_rep = inspect_g04.inspect_case(case_dir)
    assert inspect_rep["terms_summary"]["present"] is True
    assert inspect_rep["terms_summary"]["count"] == 3

    plan = build_edit_plan.build_plan(case_dir, inspect_report=inspect_rep)
    assert plan["scenario"] == "glossary_translate"
    assert plan["target_language"] == "zh"
    assert plan["edits_count"] == 3

    out_fig = out_dir / "figure.png"
    patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [
            {"id": "T01", "action": "translate", "bbox": [55, 140, 235, 200], "text": "特征提取"},
            {"id": "T02", "action": "translate", "bbox": [315, 140, 505, 200], "text": "图融合"},
            {"id": "T03", "action": "translate", "bbox": [585, 140, 745, 200], "text": "分类器"},
        ],
    )
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario=plan["scenario"])
    assert ver["status"] == "PASS", f"Verify failed: {ver}"


def test_r03_formula_fix_and_no_accidental_translation(tmp_path: Path):
    """G04-R03: Landscape flowchart 3-spot text & formula fix, Chinese prompt must preserve original language."""
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-R03",
        case_id="G04-R03",
        title="横版流程图三处文字与公式修正",
        task_md="修正横版流程图三处文字与公式：1) a-SMA -> α-SMA；2) R2 -> R² ≥ 0.95；3) 10 um -> 10 μm。",
        capability_scope={"allowed": ["text_fix", "formula_fix"]},
        font_rules={"latin_font": "Arial"},
        labels=[
            ((55, 145, 235, 195), "a-SMA"),
            ((315, 145, 505, 195), "R2"),
            ((585, 145, 745, 195), "10 um"),
        ],
    )
    plan = build_edit_plan.build_plan(case_dir)
    assert plan["scenario"] == "formula_fix"
    assert plan["target_language"] in ("en", "preserve_original")
    assert plan["target_language"] != "zh"

    out_fig = out_dir / "figure.png"
    patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [
            {"id": "E01", "action": "replace", "bbox": [55, 140, 235, 200], "text": "α-SMA"},
            {"id": "E02", "action": "replace", "bbox": [315, 140, 505, 200], "text": "R² ≥ 0.95"},
            {"id": "E03", "action": "replace", "bbox": [585, 140, 745, 200], "text": "10 μm"},
        ],
    )
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario=plan["scenario"])
    assert ver["status"] == "PASS", f"Verify failed: {ver}"


def test_r04_long_title_wrap_and_threshold_delete(tmp_path: Path):
    """G04-R04: Long title 2-line wrap without dropping qualifiers + threshold deletion."""
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-R04",
        case_id="G04-R04",
        title="技术路线长标题与阈值删除",
        task_md="将顶部短标题改为完整长标题（保留全部科学限定语并双行排版），并删除底部节点中的阈值标注 > 0.8。",
        capability_scope={"allowed": ["title_wrap", "delete_label"], "no_qualifier_drop": True},
        font_rules={"cjk_font": "Noto Sans CJK SC"},
        labels=[
            ((40, 25, 760, 65), "Workflow"),
            ((220, 340, 580, 400), "Threshold > 0.8"),
        ],
    )
    plan = build_edit_plan.build_plan(case_dir)
    assert plan["scenario"] == "long_title_and_delete"
    assert plan["no_qualifier_drop"] is True

    out_fig = out_dir / "figure.png"
    patch_res = patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [
            {
                "id": "E01",
                "action": "replace",
                "bbox": [35, 20, 765, 70],
                "text": "Multi-Modal High-Resolution Single-Cell Spatial Transcriptomics Pipeline for Early Fibrosis Staging",
            },
            {
                "id": "E02",
                "action": "delete",
                "bbox": [210, 330, 590, 410],
                "text": "",
            },
        ],
    )
    assert patch_res["patches_applied"] == 2
    assert patch_res["details"][1]["action"] == "delete"
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario=plan["scenario"])
    assert ver["status"] == "PASS", f"Verify failed: {ver}"


def test_verify_intercepts_global_redraw_drift(tmp_path: Path):
    """If an image-edit model redraws/recolors the whole figure, verify_g04 MUST FAIL."""
    orig = tmp_path / "original.png"
    drifted = tmp_path / "drifted.png"
    _make_synthetic_diagram(orig, [((60, 145, 220, 195), "MAPs")])

    # Create a completely different dark-mode / rearranged image
    img = Image.new("RGB", (800, 500), (25, 30, 45))
    draw = ImageDraw.Draw(img)
    draw.ellipse([100, 50, 700, 450], fill=(180, 60, 40), outline=(255, 220, 100), width=8)
    img.save(drifted, format="PNG")

    ver = verify_g04.verify_figures(orig, drifted, scenario="targeted_typo")
    assert ver["status"] == "FAIL"
    assert any("global_structure_drift" in issue or "color_palette_drift" in issue for issue in ver["issues"])


def test_verify_intercepts_identical_no_change(tmp_path: Path):
    """If candidate is byte-identical to original, verify_g04 MUST FAIL."""
    orig = tmp_path / "original.png"
    _make_synthetic_diagram(orig, [((60, 145, 220, 195), "MAPs")])
    ver = verify_g04.verify_figures(orig, orig, scenario="targeted_typo")
    assert ver["status"] == "FAIL"
    assert any("no_visible_edit_detected" in issue for issue in ver["issues"])


def test_write_outputs_intercepts_missing_figure(tmp_path: Path):
    """Missing required figure.png must raise FileNotFoundError."""
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-MISS",
        case_id="G04-MISS",
        title="Missing Figure Test",
        task_md="MAPs -> MMPs",
        capability_scope={},
        font_rules={},
        labels=[((60, 145, 220, 195), "MAPs")],
    )
    with pytest.raises(FileNotFoundError):
        write_g04_outputs.write_outputs(case_json_path=case_dir / "case.json", output_dir=out_dir)


def test_zero_cv2_dependency_regression(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Full pipeline must run cleanly with cv2 explicitly poisoned in sys.modules."""
    monkeypatch.setitem(sys.modules, "cv2", None)
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-NOCV2",
        case_id="G04-NOCV2",
        title="No CV2 Regression",
        task_md="MAPs -> MMPs",
        capability_scope={"target_language": "en"},
        font_rules={"latin_font": "Arial"},
        labels=[((60, 145, 220, 195), "MAPs")],
    )
    rep = inspect_g04.inspect_case(case_dir)
    plan = build_edit_plan.build_plan(case_dir, inspect_report=rep)
    out_fig = out_dir / "figure.png"
    patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [{"id": "E01", "action": "replace", "bbox": [55, 140, 235, 200], "text": "MMPs"}],
    )
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario=plan["scenario"])
    assert ver["status"] == "PASS"
    plan_p = tmp_path / "plan.json"
    ver_p = tmp_path / "ver.json"
    plan_p.write_text(json.dumps(plan), encoding="utf-8")
    ver_p.write_text(json.dumps(ver), encoding="utf-8")
    res = write_g04_outputs.write_outputs(case_dir / "case.json", out_dir, plan_p, ver_p)
    assert res["status"] == "OK"


def test_multi_schema_terms_and_formula_deletion_checklists(tmp_path: Path):
    """build_edit_plan must handle nested/list/dict terms.json and enumerate formulas & deletions."""
    # Schema 1: nested category dict + list of {english, chinese, panel}
    nested_terms = {
        "version": "1.0",
        "nodes": [
            {"english": "Encoder", "chinese": "编码器", "panel": "left"},
            {"english": "Decoder", "chinese": "解码器", "panel": "right"},
        ],
        "legend": {
            "Attention": "注意力机制",
            "Loss": "损失函数",
        },
    }
    extracted_nested = build_edit_plan.extract_terms_entries(nested_terms)
    assert len(extracted_nested) == 4
    assert {e["source"]: e["target"] for e in extracted_nested} == {
        "Encoder": "编码器",
        "Decoder": "解码器",
        "Attention": "注意力机制",
        "Loss": "损失函数",
    }

    # Schema 2: glossary container list
    glossary_terms = {"glossary": [{"source": "CO₂", "target": "CO₂"}, {"from": "Input", "to": "输入"}]}
    assert len(build_edit_plan.extract_terms_entries(glossary_terms)) == 2

    # End-to-end build_plan with nested terms + formula symbols + deletion
    case_dir, _ = _write_case_fixture(
        tmp_path / "G04-MULTI",
        case_id="G04-MULTI",
        title="词表转中文与公式阈值处理",
        task_md="按词表转中文；保留 CO₂、R²、10⁻⁶、≤ 0.05、50 μm；删除阈值 > 0.8。",
        capability_scope={"target_language": "zh"},
        font_rules={"cjk_font": "Noto Sans CJK SC"},
        labels=[((60, 145, 220, 195), "Encoder")],
        terms=nested_terms,
    )
    plan = build_edit_plan.build_plan(case_dir)
    assert plan["target_language"] == "zh"
    assert plan["edits_count"] >= 5  # 4 terms + 1 deletion
    assert any("CO₂" in s for s in plan["formula_symbols"])
    assert any("R²" in s for s in plan["formula_symbols"])
    assert any("10⁻⁶" in s for s in plan["formula_symbols"])
    assert any("0.8" in d for d in plan["deletions"])
    prompt = plan["image_edit_prompt"]
    assert "NUMBERED LABEL & GLOSSARY CHECKLIST" in prompt
    assert "FORMULA / GREEK SYMBOL / UNIT VERBATIM CHECKLIST" in prompt
    assert "DELETION / CLEAN-ERASURE CHECKLIST" in prompt
    assert "编码器" in prompt and "注意力机制" in prompt


def test_labels_check_full_schema_and_truthful_all_verified(tmp_path: Path):
    """labels_check.json must emit all required v2 fields and set all_verified truthfully."""
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-SCHEMA",
        case_id="G04-SCHEMA",
        title="Labels Check Schema Verification",
        task_md="MAPs -> MMPs",
        capability_scope={"target_language": "en"},
        font_rules={"latin_font": "Arial"},
        labels=[((60, 145, 220, 195), "MAPs")],
    )
    out_fig = out_dir / "figure.png"
    patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [{"id": "E01", "action": "replace", "bbox": [55, 140, 235, 200], "text": "MMPs"}],
    )
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario="targeted_typo")
    plan = build_edit_plan.build_plan(case_dir)
    plan_p = tmp_path / "plan.json"
    ver_p = tmp_path / "ver.json"
    labels_p = tmp_path / "labels_verified.json"
    plan_p.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    ver_p.write_text(json.dumps(ver, ensure_ascii=False), encoding="utf-8")

    # Case A: one label unverified -> all_verified MUST be False
    labels_p.write_text(
        json.dumps([
            {
                "id": "E01",
                "original_text": "MAPs",
                "target_text": "MMPs",
                "action": "replace",
                "language_mode": "en",
                "verified": True,
                "verification_method": "vlm_readback",
                "notes": "readback matched MMPs",
            },
            {
                "id": "E02",
                "original_text": "R2",
                "target_text": "R²",
                "action": "replace",
                "language_mode": "en",
                "verified": False,
                "verification_method": "vlm_readback",
                "notes": "superscript still plain 2",
            },
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    write_g04_outputs.write_outputs(
        case_json_path=case_dir / "case.json",
        output_dir=out_dir,
        edit_plan_path=plan_p,
        verify_report_path=ver_p,
        labels_override_path=labels_p,
        edit_method="image_edit_model",
    )
    lc = json.loads((out_dir / "labels_check.json").read_text(encoding="utf-8"))
    for key in ("case_id", "target_language", "all_verified", "total_labels", "verified_count", "edit_method", "pixel_audit", "labels"):
        assert key in lc, f"Missing top-level key: {key}"
    assert lc["all_verified"] is False
    assert lc["total_labels"] == 2
    assert lc["verified_count"] == 1
    for item in lc["labels"]:
        for k in ("id", "original_text", "target_text", "action", "language_mode", "verified", "verification_method", "notes"):
            assert k in item, f"Missing per-label key: {k}"


def test_formula_checklist_never_preserves_replaced_old_symbol(tmp_path: Path):
    """β -> α fix must put α in formula_symbols and NEVER put old wrong β or deleted thresholds in it."""
    case_dir, _ = _write_case_fixture(
        tmp_path / "G04-SYM",
        case_id="G04-SYM",
        title="公式符号修正 β→α",
        task_md="请修正错误符号：β-SMA -> α-SMA；保留 CO₂ 浓度不变；删除阈值 p < 0.05。",
        capability_scope={"target_language": "en"},
        font_rules={"latin_font": "Arial"},
        labels=[((60, 145, 220, 195), "β-SMA")],
    )
    plan = build_edit_plan.build_plan(case_dir)
    symbols = plan["formula_symbols"]
    assert "α" in symbols
    assert "CO₂" in symbols
    assert "β" not in symbols, f"Old wrong symbol β leaked into preservation checklist: {symbols}"
    assert not any("0.05" in s for s in symbols), f"Deleted threshold leaked into preservation checklist: {symbols}"


def test_truthful_all_verified_requires_per_label_readback_and_plan_coverage(tmp_path: Path):
    """all_verified is True ONLY when pixel audit passes AND every planned edit_id has matching read-back."""
    case_dir, out_dir = _write_case_fixture(
        tmp_path / "G04-TRUTH",
        case_id="G04-TRUTH",
        title="Truthful All-Verified Gate",
        task_md="请将 MAPs -> MMPs，并删除阈值 > 0.8。",
        capability_scope={"target_language": "en"},
        font_rules={"latin_font": "Arial"},
        labels=[((60, 145, 220, 195), "MAPs"), ((320, 145, 500, 195), "> 0.8")],
    )
    out_fig = out_dir / "figure.png"
    patch_label_pil.apply_patches(
        case_dir / "original.png",
        out_fig,
        [
            {"id": "E01", "action": "replace", "bbox": [55, 140, 235, 200], "text": "MMPs"},
            {"id": "D02", "action": "delete", "bbox": [315, 140, 505, 200], "text": ""},
        ],
    )
    ver = verify_g04.verify_figures(case_dir / "original.png", out_fig, scenario="long_title_and_delete")
    assert ver["status"] == "PASS"

    plan = build_edit_plan.build_plan(
        case_dir,
        edits_override=[
            {"id": "E01", "action": "replace", "original_text": "MAPs", "target_text": "MMPs"},
            {"id": "D02", "action": "delete", "original_text": "> 0.8", "target_text": ""},
        ],
    )
    plan_p = tmp_path / "plan.json"
    ver_p = tmp_path / "ver.json"
    labels_p = tmp_path / "labels_verified.json"
    plan_p.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    ver_p.write_text(json.dumps(ver, ensure_ascii=False), encoding="utf-8")

    # 1) Missing planned edit D02 -> all_verified MUST be False
    labels_p.write_text(
        json.dumps([
            {"id": "E01", "action": "replace", "original_text": "MAPs", "target_text": "MMPs", "observed_text": "MMPs"},
        ]),
        encoding="utf-8",
    )
    write_g04_outputs.write_outputs(case_dir / "case.json", out_dir, plan_p, ver_p, labels_p)
    lc1 = json.loads((out_dir / "labels_check.json").read_text(encoding="utf-8"))
    assert lc1["all_verified"] is False
    assert "D02" in lc1["missing_plan_ids"]

    # 2) Mismatched observed_text -> verified forced False and all_verified MUST be False
    labels_p.write_text(
        json.dumps([
            {"id": "E01", "action": "replace", "original_text": "MAPs", "target_text": "MMPs", "observed_text": "MAPs"},
            {"id": "D02", "action": "delete", "original_text": "> 0.8", "target_text": "", "erased": True},
        ]),
        encoding="utf-8",
    )
    write_g04_outputs.write_outputs(case_dir / "case.json", out_dir, plan_p, ver_p, labels_p)
    lc2 = json.loads((out_dir / "labels_check.json").read_text(encoding="utf-8"))
    assert lc2["all_verified"] is False
    assert lc2["labels"][0]["verified"] is False
    assert "mismatch" in lc2["labels"][0]["notes"]

    # 3) Full plan coverage with matching observed_text and erased=True -> all_verified MUST be True
    labels_p.write_text(
        json.dumps([
            {"id": "E01", "action": "replace", "original_text": "MAPs", "target_text": "MMPs", "observed_text": "MMPs"},
            {"id": "D02", "action": "delete", "original_text": "> 0.8", "target_text": "", "erased": True},
        ]),
        encoding="utf-8",
    )
    write_g04_outputs.write_outputs(case_dir / "case.json", out_dir, plan_p, ver_p, labels_p)
    lc3 = json.loads((out_dir / "labels_check.json").read_text(encoding="utf-8"))
    assert lc3["all_verified"] is True
    assert lc3["verified_count"] == 2
    assert lc3["missing_plan_ids"] == []
