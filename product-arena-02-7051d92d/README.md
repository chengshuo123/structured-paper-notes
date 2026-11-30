# `academic-language-polisher` (v2.5) — Fact-Preserving, Hedge-Conserving & Terminology-Locked Academic Language Polishing Skill

Target challenge: **写作02｜学术语言润色：学术写作：完成产物，也保留来源** (`product-arena-02-7051d92d`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-02-7051d92d` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/polish-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/polish_manuscript.py`), a 12-item quality checklist & 20-sentence academic editing benchmark (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-polished.md`) for polishing scientific manuscripts (**Markdown, LaTeX, DOCX, JATS XML/JSON, or PDF drafts**) with **terminology locking**, **epistemic hedge conservation**, **zero-tamper numeric/citation/formula fidelity**, and **sentence-level edit rationales (`change_log[]`)** across **JSON, Markdown, and CSV**.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`改得对 / 说得像 / 没改坏 / 讲得清`), maintenance, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-02-7051d92d`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/polish_manuscript.py` — Deterministic partial-result initializer (`init-partial`), multi-format manuscript scaffold & hedge/overclaim/numeric/citation cue extractor (`scaffold`), untruncated section-pack exporter (`dump-sections --out-md`), lexical & context anchor search (`search`, `anchor --context N`), deterministic grammar/terminology/hedge/numeric/citation validator (`validate --auto-repair --out-md --out-changes-csv --out-glossary-csv`), and contract compiler (`compile --scaffold`).
- `references/polish-schema.md` — Field dictionary for `terminology_glossary`, `polished_segments`, `change_log`, `quality_audit`, and `uncertainty_and_gaps`.
- `references/runtime.md` — Runtime contract adaptation (`case_id`, `output_contract`, `init-partial`, `compile`) and failure/degradation handling.
- `references/evaluation-rubric.md` — 12-item quality checklist, baseline-vs-Skill value boundary comparison, and 20-sentence academic language polishing benchmark.
- `templates/polish-template.json` — Reusable skeleton template for authoring `polished.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated academic polishing JSON output on the synthetic catalysis manuscript fixture (labeled `synthetic_example_only: true`).
- `examples/sample-polished.md` — Complete rendered Markdown polished manuscript & sentence-level edit log on the synthetic fixture.

## 2. Quick Start & Local Verification

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/polish_manuscript.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Build the deterministic section outline, paragraph anchor index, and linguistic audit cues
python scripts/polish_manuscript.py scaffold manuscript.md \
  --out work/scaffold.json --case-id "synthetic-polish-example-01"

# 2. Export the 100% untruncated section-by-section manuscript pack with linguistic flags
python scripts/polish_manuscript.py dump-sections work/scaffold.json --out-md work/sections_full.md

# 3. Validate Agent-authored polished manuscript (with --auto-repair) and emit Markdown + CSV views
python scripts/polish_manuscript.py validate \
  --scaffold work/scaffold.json \
  --polished work/polished.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-md output/polished_manuscript.md \
  --out-changes-csv output/change_log.csv \
  --out-glossary-csv output/terminology_glossary.csv \
  --report output/validation_report.json

# 4. Compile validated polished manuscript into the exact output_contract required by /input/case.json
python scripts/polish_manuscript.py compile \
  --scaffold work/scaffold.json \
  --polished work/polished.json \
  --case examples/minimal-case.json \
  --out output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Journal manuscripts, thesis chapters, grant proposals, peer-review rebuttals, and bilingual abstracts in Markdown, LaTeX, DOCX, JATS XML/JSON, or PDF.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-02-7051d92d`.
