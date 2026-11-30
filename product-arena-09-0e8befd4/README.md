# `nanopub-extractor` (v2.5) — Evidence-Linked Scientific Nanopublication Extraction & Verification Skill

Target challenge: **阅读14｜Nanopublication：科研阅读：回答问题，也给出依据** (`product-arena-09-0e8befd4`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-09-0e8befd4` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/nanopub-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/nanopub_extract.py`), a 12-item quality checklist & 20-assertion reusable benchmark (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-nanopubs.md`) for decomposing scientific papers (**PDF, JATS XML/JSON, DOCX, Markdown, or LaTeX/plain text**) into atomic, verifiable **Nanopublications** (`Assertion` + `Provenance` + `PublicationInfo`) exported across **JSON, Markdown, and CSV**.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`拆得细 / 对得上 / 追得回 / 读得懂`), maintenance, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-09-0e8befd4`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/nanopub_extract.py` — Deterministic partial-result initializer (`init-partial`), multi-format scaffold builder (`scaffold`), untruncated section-pack exporter (`dump-sections --out-md`), lexical & context anchor search (`search`, `anchor --context N`), atomic Nanopublication & provenance validator with off-by-one anchor alignment and ellipsis quote expansion (`validate --auto-repair --out-md --out-csv`), and contract compiler (`compile --scaffold`).
- `references/nanopub-schema.md` — Field dictionary for `nanopublications` (`assertion`, `provenance`, `publication_info`), controlled predicate vocabulary, and `entity_glossary`.
- `references/runtime.md` — Runtime contract adaptation (`case_id`, `output_contract`, `init-partial`, `compile`) and failure/degradation handling.
- `references/evaluation-rubric.md` — 12-item quality checklist (`质量检查与自查清单`), baseline-vs-Skill value boundary comparison, 20 reusable atomic Nanopublication exemplars, and 22/22 local regression verification summary.
- `templates/nanopub-template.json` — Reusable skeleton template for authoring `nanopublications.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated Nanopublication JSON output on the synthetic catalysis fixture (labeled `synthetic_example_only: true`).
- `examples/sample-nanopubs.md` — Complete rendered Markdown Nanopublication report on the synthetic catalysis fixture.

## 2. Quick Start & Local Verification

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/nanopub_extract.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Parse a scientific PDF into column-ordered blocks and tables (skip for JATS XML/JSON, DOCX, or Markdown)
python scripts/parse_pdf.py paper.pdf --out work/parsed --ocr auto --time-budget 180

# 2. Build the deterministic section outline, metadata, and source anchor index
python scripts/nanopub_extract.py scaffold work/parsed/document.json \
  --out work/scaffold.json --case-id "synthetic-nanopub-example-01"

# 3. Export the 100% untruncated section-by-section anchor pack or search specific anchors
python scripts/nanopub_extract.py dump-sections work/scaffold.json --out-md work/sections_full.md
python scripts/nanopub_extract.py search work/scaffold.json --query "selectivity" --limit 10
python scripts/nanopub_extract.py anchor work/scaffold.json --id p0001-b0011 --context 1

# 4. Validate Agent-authored Nanopublications (with --auto-repair) and emit Markdown + CSV views
python scripts/nanopub_extract.py validate \
  --scaffold work/scaffold.json \
  --nanopubs work/nanopublications.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-md output/nanopublications.md \
  --out-csv output/nanopublications.csv \
  --report output/validation_report.json

# 5. Compile validated Nanopublications into the exact output_contract shape required by /input/case.json
python scripts/nanopub_extract.py compile \
  --scaffold work/scaffold.json \
  --nanopubs work/nanopublications.json \
  --case examples/minimal-case.json \
  --out output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Empirical, theoretical, and review articles in PDF, JATS XML/JSON, DOCX, Markdown, or LaTeX across chemistry, chemical engineering, materials science, biology, medicine, physics, and computer science.
- **Known Limitations**:
  - Scanned PDFs without a native text layer require system Tesseract 5.x or visual page inspection (`--render-pages`); unrecoverable regions are reported as `state: "unreadable"` rather than guessed.
  - Visual-only trend lines in figures or complex multi-line equations without text layers are flagged with `verification_mode: "requires_human_confirmation"`.
- **Self-Check & Rubric**: See `references/evaluation-rubric.md` for the 12-item quality checklist, 20 reusable Nanopublication exemplars, and value-boundary analysis.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-09-0e8befd4`.
