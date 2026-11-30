# `intro-related-work-writer` (v2.5) — Source-Grounded, Citation-Verified Introduction & Related Work Authoring Skill

Target challenge: **写作08｜引言与相关工作写作：学术写作：完成产物，也保留来源** (`product-arena-04-4b82ad21`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-04-4b82ad21` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/intro-related-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/write_intro_related.py`), a 12-item quality checklist & comparative taxonomy benchmark (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-intro-related.md`) for authoring publication-ready **Introduction and Related Work sections** (`manuscript_text` + `research_background` + `related_work_taxonomy` + `research_gaps` + `contributions` + `citation_registry`) across **JSON, Markdown, and CSV**.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`立得住 / 分得清 / 说得实 / 对得上`), maintenance, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-04-4b82ad21`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/write_intro_related.py` — Deterministic partial-result initializer (`init-partial`), multi-source literature & manuscript scaffold builder (`scaffold`), untruncated evidence-pack exporter (`dump-sections --out-md`), lexical & context anchor search (`search`, `anchor --context N`), deterministic closed-world citation, taxonomy, gap, and contribution validator (`validate --auto-repair --out-md --out-citations-csv --out-taxonomy-csv`), and contract compiler (`compile --scaffold`).
- `references/intro-related-schema.md` — Field dictionary for `manuscript_text`, `research_background`, `related_work_taxonomy`, `research_gaps`, `contributions`, and `citation_registry`.
- `references/runtime.md` — Runtime contract adaptation (`case_id`, `output_contract`, `init-partial`, `compile`) and failure/degradation handling.
- `references/evaluation-rubric.md` — 12-item quality checklist, baseline-vs-Skill value boundary comparison, and comparative literature taxonomy benchmark.
- `templates/intro-related-template.json` — Reusable skeleton template for authoring `intro_related.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated Introduction & Related Work JSON output on the synthetic catalysis literature package (labeled `synthetic_example_only: true`).
- `examples/sample-intro-related.md` — Complete rendered Markdown Introduction & Related Work report on the synthetic fixture.

## 2. Quick Start & Local Verification

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/write_intro_related.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Build the unified multi-source literature and experimental notes scaffold
python scripts/write_intro_related.py scaffold /input \
  --out /app/work/scaffold.json --case-id "synthetic-intro-related-example-01"

# 2. Export the 100% untruncated literature & section reading pack
python scripts/write_intro_related.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md

# 3. Validate Agent-authored Introduction & Related Work (with --auto-repair) and emit Markdown + CSV views
python scripts/write_intro_related.py validate \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/intro_related.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-md /app/output/introduction_and_related_work.md \
  --out-citations-csv /app/output/citation_coverage.csv \
  --out-taxonomy-csv /app/output/related_work_taxonomy.csv \
  --report /app/output/validation_report.json

# 4. Compile validated draft into the exact output_contract required by /input/case.json
python scripts/write_intro_related.py compile \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/intro_related.json \
  --case examples/minimal-case.json \
  --out /app/output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Journal papers, conference submissions, thesis chapters, and survey sections across chemical engineering, materials science, biomedicine, physics, and computer science.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-04-4b82ad21`.
