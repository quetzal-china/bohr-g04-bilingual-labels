---
name: scientific-figure-bilingual-labels
description: >-
  Fix spelling errors, scientific symbols, formulas, long titles, threshold
  deletions, and Chinese/English bilingual label typesetting on scientific
  figures while preserving original diagram structure, layout, and locked
  language version. Produces figure.png, labels_check.json, and result.json.
---

# Scientific Figure Text Correction & Bilingual Label Typesetting (G04)

This skill guides an AI agent (including text-only terminal harnesses) through a deterministic 5-step closed loop for editing labels on scientific raster figures (`/input/original.png`) without altering non-target graphics, colors, or relationships.

All helper scripts live under `/skills/weekly-skill/scripts/` (or `./scripts/` relative to this file) and rely strictly on Python stdlib + `PIL + numpy + scipy` (**zero `cv2`**).

## Mandatory Step 0 — Read All Inputs & Environment Resources First

Before making any decision or calling any model, read:
1. `/input/task.md` — exact label corrections, symbol/formula fixes, deletions, or layout requests.
2. `/input/case.json` — `case_id`, `input_files`, `output_root` (`/app/output`), and `output_contract`.
3. `/input/capability_scope.json` — allowed operations and language/scope boundaries.
4. `/input/font_rules.json` — required font families, hierarchy, sizing, and language rules.
5. `/input/terms.json` (if present) — confirmed English-to-Chinese or bilingual glossary.
6. `environment/resources.yaml` (check `/app/environment/resources.yaml` or `environment/resources.yaml`) — declared image-editing / image-generation APIs or CLIs and VLM / OCR verification tools.

## Non-Negotiable Scientific & Language Rules

- **Lock the target language version**: NEVER translate an English figure into Chinese merely because `/input/task.md` is written in Chinese. Only translate when `capability_scope.json`, `terms.json`, or `task.md` explicitly requests Chinese or bilingual output.
- **Never drop scientific qualifiers**: When a replacement label or title is longer than the original, use balanced 2-line wrapping and slight font-size scaling—NEVER omit qualifiers, units, statistical conditions, or chemical/biological prefixes to make text fit.
- **Exact symbol & formula fidelity**: Preserve Greek letters (`α, β, γ, μ, Δ`), subscripts/superscripts (`CO₂`, `R²`, `10⁻⁶`), inequalities (`≤, ≥, ±`), and standard units verbatim.
- **Preserve non-target graphics**: Arrows, boxes, icons, curves, color palettes, canvas aspect ratio, and untouched labels must remain identical to `/input/original.png`.
- **Honor `output_contract`**: Always generate actual files under `/app/output/` (`figure.png`, `labels_check.json`, and `result.json` with `case_id` + all contract fields).

---

## 5-Step Closed-Loop Workflow

### Step 1 — Inspect Inputs, Original Image & Runtime Resources
Run `inspect_g04.py` to measure image dimensions, aspect ratio, dominant palette, available system CJK/Latin fonts, parsed JSON specs, and available tools in `environment/resources.yaml`:

```bash
python3 /skills/weekly-skill/scripts/inspect_g04.py \
  --input-dir /input \
  --out /app/work/inspect_report.json
```

Review the JSON output carefully:
- Confirm `image.width`, `image.height`, `image.orientation`, and `image.estimated_bg_hex`.
- Check `resources.image_edit_tools` and `resources.vlm_ocr_tools`.
- Check `terms_summary.count` and `font_rules` / `capability_scope`.

### Step 2 — Build Locked Edit Plan & Precision Prompt
Parse every requested edit from `/input/task.md` (and `/input/terms.json` if present) into a clean list (if `task.md` has complex prose edits beyond `terms.json`, save them to `/app/work/edits.json` with fields `id, action, original_text, target_text, location_hint`), then run `build_edit_plan.py`:

```bash
python3 /skills/weekly-skill/scripts/build_edit_plan.py \
  --input-dir /input \
  --inspect-report /app/work/inspect_report.json \
  --out /app/work/edit_plan.json \
  --prompt-out /app/work/image_edit_prompt.txt
```
*(Pass `--edits-json /app/work/edits.json` when supplying explicit parsed edits, and `--target-language en|zh|bilingual|preserve_original` only if overriding auto-detection.)*

`build_edit_plan.py` automatically locks `target_language`, selects one of 4 scenario templates (`targeted_typo`, `glossary_translate`, `formula_fix`, `long_title_and_delete`), and writes the locked prompt. Consult `references/PROMPT_AND_RULES.md` for scenario-specific wording, formula rules, and bilingual wrapping norms.

### Step 3 — Generate `/app/output/figure.png`
1. **Primary path (platform image-edit model)**: Use the image-editing / image-generation tool declared in `environment/resources.yaml`.
   - Pass `/input/original.png` as the reference input image.
   - Pass the locked prompt from `/app/work/image_edit_prompt.txt`.
   - Match the original canvas aspect ratio / resolution (`inspect_report.json`).
   - Save the generated image to `/app/output/figure.png`.
2. **Surgical fallback path (`patch_label_pil.py`)**: If `environment/resources.yaml` provides no image-editing tool, OR if an image-edit pass left a tiny localized typo / stray threshold text on a flat background, apply deterministic local background-sampled redraw via `patch_label_pil.py`:

```bash
python3 /skills/weekly-skill/scripts/patch_label_pil.py \
  --input /input/original.png \
  --output /app/output/figure.png \
  --patches-json /app/work/patches.json
```
*(Each patch item: `{"id": "E01", "action": "replace"|"delete", "bbox": [x0, y0, x1, y1], "text": "...", "align": "center"}`.)*

### Step 4 — Quantitative Pixel Audit & Optional VLM/OCR Read-Back
Run `verify_g04.py` (zero `cv2`) to audit `/app/output/figure.png` against `/input/original.png`:

```bash
python3 /skills/weekly-skill/scripts/verify_g04.py \
  --original /input/original.png \
  --candidate /app/output/figure.png \
  --scenario <scenario_from_edit_plan> \
  --out /app/work/verify_report.json
```

Check the text report:
- `status == "PASS"` (aspect ratio preserved, non-blank, `grid_corr` & `color_hist_cosine` above threshold so the figure was not redrawn, `changed_pixel_ratio` within expected range, `changed_regions` localized to target areas, no 2px edge clipping).
- **If `resources.vlm_ocr_tools` is non-empty**: Call the environment's VLM or OCR tool on `/app/output/figure.png` to read back every modified label, formula, and language version, confirming zero typos, zero untranslated glossary items, and zero accidental translations.
- **Iterate up to 2–3 rounds** if `verify_g04.py` fails or VLM/OCR spots a typo, crowding, or redraw drift: tighten the prompt (or apply a surgical `patch_label_pil.py` touch-up) and re-verify.

### Step 5 — Write `labels_check.json` & Contract-Validated `result.json`
Once `/app/output/figure.png` passes verification, run `write_g04_outputs.py`:

```bash
python3 /skills/weekly-skill/scripts/write_g04_outputs.py \
  --case-json /input/case.json \
  --edit-plan /app/work/edit_plan.json \
  --verify-report /app/work/verify_report.json \
  --edit-method image_edit_model
```
*(If you performed VLM/OCR read-back or built a custom per-label verification table, pass `--labels-json /app/work/labels_verified.json` and/or `--vlm-notes "..."`.)*

Confirm the script exits `0` and prints `"status": "OK"`, verifying:
- `/app/output/figure.png` exists and is non-empty.
- `/app/output/labels_check.json` exists, is valid UTF-8 JSON (`allow_nan=False`), and lists every target label's original text, target text, action, language version, and verification status.
- `/app/output/result.json` exists, contains `case_id`, and matches every required field in `/input/case.json`'s `output_contract`.
