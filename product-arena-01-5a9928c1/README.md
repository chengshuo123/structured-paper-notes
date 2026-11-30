# `scientific-literature-translator` (v2.5) — Terminology-Locked, Paragraph-Aligned & Fact-Verified Scientific Translation Skill

Target challenge: **阅读03｜文献翻译：科研阅读：回答问题，也给出依据** (`product-arena-01-5a9928c1`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-01-5a9928c1` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/translation-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/translate_paper.py`), a 12-item quality checklist & 25-term cross-disciplinary terminology benchmark (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-translation.md`) for translating scientific papers (**PDF, JATS XML/JSON, DOCX, Markdown, or LaTeX/plain text**) into **terminology-locked**, **1-to-1 paragraph-aligned**, and **fact/number/formula/citation-verified** bilingual translations exported across **JSON, Markdown, and CSV**.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`术语稳 / 段落全 / 关系准 / 可核验`), maintenance, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-01-5a9928c1`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/translate_paper.py` — Deterministic partial-result initializer (`init-partial`), multi-format scaffold & numeric/citation/term cue extractor (`scaffold`), untruncated section-pack exporter (`dump-sections --out-md`), lexical & context anchor search (`search`, `anchor --context N`), deterministic terminology/alignment/numeric/citation/negation validator (`validate --auto-repair --out-md --out-glossary-csv --out-segments-csv`), and contract compiler (`compile --scaffold`).
- `references/translation-schema.md` — Field dictionary for `glossary`, `bilingual_segments`, `quality_audit`, and `uncertainty_and_gaps`.
- `references/runtime.md` — Runtime contract adaptation (`case_id`, `output_contract`, `init-partial`, `compile`) and failure/degradation handling.
- `references/evaluation-rubric.md` — 12-item quality checklist, baseline-vs-Skill value boundary comparison, and 25-term cross-disciplinary scientific terminology benchmark.
- `templates/translation-template.json` — Reusable skeleton template for authoring `translation.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated bilingual translation JSON output on the synthetic catalysis fixture (labeled `synthetic_example_only: true`).
- `examples/sample-translation.md` — Complete rendered Markdown bilingual translation report on the synthetic catalysis fixture.

## 2. Quick Start & Local Verification

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/translate_paper.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Parse a scientific PDF into column-ordered blocks and tables (skip for JATS XML/JSON, DOCX, or Markdown)
python scripts/parse_pdf.py paper.pdf --out work/parsed --ocr auto --time-budget 180

# 2. Build the deterministic section outline, paragraph anchor index, and numeric/citation/acronym cues
python scripts/translate_paper.py scaffold work/parsed/document.json \
  --out work/scaffold.json --case-id "synthetic-translation-example-01"

# 3. Export the 100% untruncated section-by-section anchor pack
python scripts/translate_paper.py dump-sections work/scaffold.json --out-md work/sections_full.md

# 4. Validate Agent-authored bilingual translation (with --auto-repair) and emit Markdown + CSV views
python scripts/translate_paper.py validate \
  --scaffold work/scaffold.json \
  --translation work/translation.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-md output/bilingual_translation.md \
  --out-glossary-csv output/glossary.csv \
  --out-segments-csv output/bilingual_segments.csv \
  --report output/validation_report.json

# 5. Compile validated translation into the exact output_contract required by /input/case.json
python scripts/translate_paper.py compile \
  --scaffold work/scaffold.json \
  --translation work/translation.json \
  --case examples/minimal-case.json \
  --out output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Scientific papers, technical reports, and review articles in PDF, JATS XML/JSON, DOCX, Markdown, or LaTeX across chemical engineering, chemistry, materials science, biomedicine, physics, and computer science.
- **Known Limitations**:
  - Image-only formulas or blurred scanned equations without a text layer require visual inspection (`--render-pages`) and are flagged with `verification_mode: "requires_human_confirmation"`.
  - Unpaginated JATS XML/JSON and DOCX sources carry `page_basis: "unpaginated"` and preserve `"page": null`.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-01-5a9928c1`.
