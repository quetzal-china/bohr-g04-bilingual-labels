# Bohr G04: Scientific Figure Text Correction & Bilingual Label Typesetting (`challenge-f2630d48`)

Zero-OpenCV (`cv2`-free) hybrid closed-loop skill for scientific figure label correction, formula fidelity, long-title wrapping, threshold deletion, and Chinese/English bilingual typesetting.

## Layout
- [`skill/`](skill/) — Submission-ready pure UTF-8 text Skill package (`SKILL.md`, `SUBMISSION.md`, `GITHUB_URL.txt`, `references/PROMPT_AND_RULES.md`, `scripts/*.py`)
- [`tests/test_g04.py`](tests/test_g04.py) — Synthetic 4-case (`G04-R01` ~ `G04-R04`) closed-loop & `cv2`-blocked regression suite
- [`tools/pack_check.py`](tools/pack_check.py) — Pure-text & contract preflight verifier
