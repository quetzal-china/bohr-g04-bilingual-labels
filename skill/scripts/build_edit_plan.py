#!/usr/bin/env python3
"""Build a locked G04 edit plan and high-precision image-edit prompt.

Locks target language version (preventing accidental EN->ZH translation from Chinese prompts),
protects scientific qualifiers, classifies into 4 scenario templates, and emits edit_plan.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _load_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _flatten_strings(obj: Any) -> str:
    if obj is None:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return " ".join(_flatten_strings(v) for v in obj.values())
    if isinstance(obj, list):
        return " ".join(_flatten_strings(v) for v in obj)
    return str(obj)


def detect_target_language(
    case_json: dict[str, Any] | None,
    capability_scope: Any,
    font_rules: Any,
    terms_raw: Any,
    task_text: str,
    override: str | None = None,
) -> tuple[str, str]:
    """Return (target_language, reason). Values: 'en', 'zh', 'bilingual', 'preserve_original'."""
    if override:
        ov = override.strip().lower()
        if ov in ("en", "english"):
            return "en", "explicit_cli_override"
        if ov in ("zh", "chinese", "cn"):
            return "zh", "explicit_cli_override"
        if ov in ("bilingual", "zh-en", "en-zh"):
            return "bilingual", "explicit_cli_override"
        if ov in ("preserve_original", "preserve"):
            return "preserve_original", "explicit_cli_override"

    # 1. Check structured fields in capability_scope and font_rules
    for source_name, cfg in (("capability_scope", capability_scope), ("font_rules", font_rules)):
        if not isinstance(cfg, dict):
            continue
        for key in ("target_language", "output_language", "language_version", "language", "lang"):
            val = cfg.get(key)
            if isinstance(val, str) and val.strip():
                v = val.strip().lower()
                if any(k in v for k in ("bilingual", "双语", "中英")):
                    return "bilingual", f"{source_name}.{key}={val}"
                if any(k in v for k in ("zh", "chinese", "中文", "简体")):
                    return "zh", f"{source_name}.{key}={val}"
                if any(k in v for k in ("en", "english", "英文", "保持英文")):
                    return "en", f"{source_name}.{key}={val}"

    title = (case_json or {}).get("title", "") if isinstance(case_json, dict) else ""
    combined = f"{title}\n{task_text}\n{_flatten_strings(capability_scope)}"

    # 2. Explicit keep-English / do-not-translate signals take precedence over Chinese prose!
    keep_en_patterns = (
        r"保持英文",
        r"英文版",
        r"不要翻译",
        r"不得.*翻[译成].*中文",
        r"keep\s+english",
        r"english\s+only",
        r"do\s+not\s+translate",
    )
    if any(re.search(p, combined, re.IGNORECASE) for p in keep_en_patterns):
        return "en", "explicit_keep_english_directive"

    # 3. Explicit bilingual request
    if re.search(r"(中英双语|双语版|bilingual\s+version|bilingual\s+label)", combined, re.IGNORECASE):
        return "bilingual", "explicit_bilingual_directive"

    # 4. Explicit translate-to-Chinese request or EN->ZH glossary file present
    zh_request_patterns = (
        r"转[为成]?中文",
        r"改为中文",
        r"翻[译成].*中文",
        r"中文版",
        r"按.*词表.*中文",
        r"translate\s+to\s+chinese",
        r"chinese\s+version",
    )
    if any(re.search(p, combined, re.IGNORECASE) for p in zh_request_patterns):
        return "zh", "explicit_translate_to_chinese_directive"

    if terms_raw is not None:
        return "zh", "terms_json_present_default_zh"

    # 5. Anti-hallucination default: NEVER translate just because task.md is in Chinese
    return "preserve_original", "no_translation_requested_lock_original_language"


def classify_scenario(
    title: str,
    task_text: str,
    terms_entries: list[dict[str, str]],
    edits: list[dict[str, Any]],
    target_language: str,
) -> str:
    combined = f"{title}\n{task_text}"
    if terms_entries or target_language in ("zh", "bilingual"):
        return "glossary_translate"
    has_delete = any(e.get("action") == "delete" for e in edits) or bool(
        re.search(r"(删除|去掉|移除|阈值|长标题|换行|delete|remove)", combined, re.IGNORECASE)
    )
    if has_delete and re.search(r"(长标题|标题|换行|阈值|技术路线|delete|remove)", combined, re.IGNORECASE):
        return "long_title_and_delete"
    has_formula = bool(
        re.search(r"([α-ωΑ-Ωμ±≤≥×÷^_]|公式|formula|下标|上标|subscript|superscript)", combined, re.IGNORECASE)
    )
    if has_formula:
        return "formula_fix"
    return "targeted_typo"


def _extract_terms_entries(terms_raw: Any) -> list[dict[str, str]]:
    if terms_raw is None:
        return []
    out: list[dict[str, str]] = []
    if isinstance(terms_raw, list):
        for item in terms_raw:
            if isinstance(item, dict):
                src = item.get("source") or item.get("en") or item.get("from") or item.get("original") or ""
                tgt = item.get("target") or item.get("zh") or item.get("to") or item.get("replacement") or ""
                if src or tgt:
                    out.append({"source": str(src), "target": str(tgt)})
    elif isinstance(terms_raw, dict):
        for key in ("terms", "glossary", "items"):
            if isinstance(terms_raw.get(key), list):
                return _extract_terms_entries(terms_raw[key])
        if isinstance(terms_raw.get("mappings"), dict):
            for k, v in terms_raw["mappings"].items():
                out.append({"source": str(k), "target": str(v)})
        else:
            for k, v in terms_raw.items():
                if isinstance(v, (str, int, float)):
                    out.append({"source": str(k), "target": str(v)})
    return out


def _auto_extract_edits(
    terms_entries: list[dict[str, str]],
    task_text: str,
    target_language: str,
) -> list[dict[str, Any]]:
    edits: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for idx, entry in enumerate(terms_entries, start=1):
        src, tgt = entry["source"], entry["target"]
        key = (src, tgt)
        if key in seen:
            continue
        seen.add(key)
        edits.append({
            "id": f"T{idx:02d}",
            "action": "translate" if target_language in ("zh", "bilingual") else "replace",
            "original_text": src,
            "target_text": tgt,
            "location_hint": "as shown in original figure",
            "source": "terms.json",
        })

    # Extract explicit arrow replacements from task.md (e.g., MAPs -> MMPs or MAPs→MMPs)
    pattern = re.compile(r"[`\"'「“]?([A-Za-z0-9_\-\u4e00-\u9fffα-ωΑ-Ωμ±≤≥^/]+)[`\"'」”]?\s*(?:->|→|=>|改为|替换为)\s*[`\"'「“]?([A-Za-z0-9_\-\u4e00-\u9fffα-ωΑ-Ωμ±≤≥^/]+)[`\"'」”]?")
    for match in pattern.finditer(task_text):
        src, tgt = match.group(1).strip(), match.group(2).strip()
        if not src or not tgt or src == tgt:
            continue
        if (src, tgt) in seen:
            continue
        seen.add((src, tgt))
        edits.append({
            "id": f"E{len(edits) + 1:02d}",
            "action": "replace",
            "original_text": src,
            "target_text": tgt,
            "location_hint": "check task.md for exact panel/node",
            "source": "task.md",
        })
    return edits


def _build_prompt(
    scenario: str,
    target_language: str,
    image_info: dict[str, Any],
    edits: list[dict[str, Any]],
    font_rules: Any,
    task_text: str,
) -> tuple[str, list[str]]:
    w = image_info.get("width", "original")
    h = image_info.get("height", "original")

    lang_instruction = {
        "en": "LOCKED LANGUAGE = ENGLISH ONLY. Keep every existing English label in English. DO NOT translate any text into Chinese even though instructions may be in Chinese.",
        "preserve_original": "LOCKED LANGUAGE = PRESERVE ORIGINAL FIGURE LANGUAGE. Keep all non-target labels in their exact original language. DO NOT translate English labels into Chinese.",
        "zh": "LOCKED LANGUAGE = SIMPLIFIED CHINESE (per confirmed glossary). Replace every English label listed in the glossary with its exact Chinese translation; keep standard symbols/acronyms/numbers/units unchanged unless specified.",
        "bilingual": "LOCKED LANGUAGE = CHINESE-ENGLISH BILINGUAL. Display both languages cleanly with consistent hierarchy (e.g., Chinese primary + English secondary or vice versa as specified) without overlapping shapes.",
    }[target_language]

    scenario_guidance = {
        "targeted_typo": (
            "SCENARIO: Targeted local typo/label correction. "
            "Edit ONLY the specified text token(s) in-place. Match exact font family, weight, size, color, alignment, and background fill. "
            "Every single non-target pixel, icon, arrow, box, color, and label must remain 100% identical to the reference image."
        ),
        "glossary_translate": (
            "SCENARIO: Glossary-locked Chinese/Bilingual figure conversion. "
            "Translate ONLY according to the confirmed glossary below—never invent alternative translations or drop scientific qualifiers. "
            "Keep all boxes, arrows, node coordinates, colors, icons, and flowchart topology identical. "
            "Use clean balanced 2-line wrapping and slight font scaling if a Chinese/bilingual label is wider than its box, never overflowing borders."
        ),
        "formula_fix": (
            "SCENARIO: Multi-spot text & scientific formula/symbol correction. "
            "Render Greek letters, subscripts, superscripts, inequalities, and units crisply with exact mathematical notation. "
            "Do not alter surrounding flowchart geometry, arrows, color coding, or untouched labels."
        ),
        "long_title_and_delete": (
            "SCENARIO: Long title wrapping & threshold/annotation deletion. "
            "Wrap long titles naturally across 2 lines with generous padding inside the header/box—NEVER drop scientific qualifiers to make text shorter. "
            "For deleted items (e.g., threshold labels), cleanly inpaint with the exact surrounding background fill/gradient so no ghost characters or stray lines remain."
        ),
    }[scenario]

    edit_lines = []
    for e in edits:
        act = e.get("action", "replace").upper()
        orig = e.get("original_text", "")
        tgt = e.get("target_text", "")
        loc = e.get("location_hint", "")
        if act == "DELETE":
            edit_lines.append(f"- [{e.get('id', 'E')}] DELETE: \"{orig}\" (location: {loc}) -> cleanly erase and restore background.")
        else:
            edit_lines.append(f"- [{e.get('id', 'E')}] {act}: \"{orig}\" -> \"{tgt}\" (location: {loc})")

    if not edit_lines:
        edit_lines.append("- Follow the exact label edits stated in task.md (see TASK SUMMARY below).")

    font_str = json.dumps(font_rules, ensure_ascii=False) if font_rules else "Match original sans-serif scientific figure typography."

    negative_constraints = [
        "DO NOT redraw, restyle, recolor, or rearrange the overall figure layout or arrows.",
        "DO NOT translate labels into another language unless explicitly required by the locked language rule.",
        "DO NOT drop, abbreviate, or paraphrase scientific qualifiers, units, or numerical values.",
        "DO NOT allow text to overlap arrows, borders, icons, or adjacent labels.",
        "DO NOT crop edges or change the canvas aspect ratio.",
    ]

    prompt = "\n".join([
        f"Edit the provided scientific figure (reference canvas {w}x{h}) with surgical precision.",
        "",
        f"1. {lang_instruction}",
        f"2. {scenario_guidance}",
        f"3. TYPOGRAPHY & FONT RULES: {font_str}",
        "4. EXACT LABEL EDITS TO APPLY:",
        *edit_lines,
        "",
        "5. STRICT PRESERVATION & NEGATIVE CONSTRAINTS:",
        *[f"- {c}" for c in negative_constraints],
        "",
        "6. TASK CONTEXT (for exact spatial disambiguation):",
        task_text.strip()[:1200],
    ])
    return prompt, negative_constraints


def build_plan(
    input_dir: Path,
    edits_override: list[dict[str, Any]] | None = None,
    language_override: str | None = None,
    inspect_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    case_json = _load_json(input_dir / "case.json") or {}
    font_rules = _load_json(input_dir / "font_rules.json")
    capability_scope = _load_json(input_dir / "capability_scope.json")
    terms_raw = _load_json(input_dir / "terms.json")
    task_md = input_dir / "task.md"
    task_text = task_md.read_text(encoding="utf-8", errors="replace") if task_md.exists() else ""

    terms_entries = _extract_terms_entries(terms_raw)
    target_language, lang_reason = detect_target_language(
        case_json=case_json,
        capability_scope=capability_scope,
        font_rules=font_rules,
        terms_raw=terms_raw,
        task_text=task_text,
        override=language_override,
    )

    edits = edits_override if edits_override is not None else _auto_extract_edits(terms_entries, task_text, target_language)
    title = case_json.get("title", "") if isinstance(case_json, dict) else ""
    scenario = classify_scenario(title, task_text, terms_entries, edits, target_language)

    image_info = (inspect_report or {}).get("image", {})
    prompt, negative_constraints = _build_prompt(
        scenario=scenario,
        target_language=target_language,
        image_info=image_info,
        edits=edits,
        font_rules=font_rules,
        task_text=task_text,
    )

    return {
        "case_id": case_json.get("case_id"),
        "title": title,
        "scenario": scenario,
        "target_language": target_language,
        "language_lock_reason": lang_reason,
        "no_qualifier_drop": True,
        "edits_count": len(edits),
        "edits": edits,
        "font_rules": font_rules,
        "capability_scope": capability_scope,
        "negative_constraints": negative_constraints,
        "image_edit_prompt": prompt,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build locked G04 edit plan and image-edit prompt.")
    parser.add_argument("--input-dir", default="/input", help="Directory containing case.json, task.md, etc.")
    parser.add_argument("--inspect-report", default=None, help="Optional inspect_report.json from inspect_g04.py")
    parser.add_argument("--edits-json", default=None, help="Optional JSON file containing explicit list of edit items")
    parser.add_argument("--target-language", default=None, help="Optional explicit language override: en|zh|bilingual|preserve_original")
    parser.add_argument("--out", default="/app/work/edit_plan.json", help="Output path for edit_plan.json")
    parser.add_argument("--prompt-out", default=None, help="Optional path to write plain-text image-edit prompt")
    args = parser.parse_args()

    inspect_rep = _load_json(Path(args.inspect_report)) if args.inspect_report else None
    edits_override = _load_json(Path(args.edits_json)) if args.edits_json else None
    if isinstance(edits_override, dict) and "edits" in edits_override:
        edits_override = edits_override["edits"]

    plan = build_plan(
        input_dir=Path(args.input_dir),
        edits_override=edits_override,
        language_override=args.target_language,
        inspect_report=inspect_rep,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False)
    out_path.write_text(text + "\n", encoding="utf-8")

    if args.prompt_out:
        p_out = Path(args.prompt_out)
        p_out.parent.mkdir(parents=True, exist_ok=True)
        p_out.write_text(plan["image_edit_prompt"] + "\n", encoding="utf-8")

    summary = {
        "case_id": plan["case_id"],
        "scenario": plan["scenario"],
        "target_language": plan["target_language"],
        "language_lock_reason": plan["language_lock_reason"],
        "edits_count": plan["edits_count"],
        "edit_plan_path": str(out_path),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
