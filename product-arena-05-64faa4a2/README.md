# `methods-experiments-writer` (v2.5) — Reproducible, Config/Log-Aligned Methods & Experiments Authoring Skill

Target challenge: **写作09｜方法与实验章节写作：学术写作：完成产物，也保留来源** (`product-arena-05-64faa4a2`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-05-64faa4a2` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/methods-experiments-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/write_methods_experiments.py`), a 12-item quality checklist & 6-pillar reproducibility rubric (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-methods-experiments.md`) for turning scattered experimental records (**lab notes, YAML/JSON/TOML configs, execution logs, scripts, JATS XML/JSON, DOCX, or PDFs**) into reproducible **Methods and Experiments chapters** across **JSON, Markdown, and CSV**.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`写得全 / 写得准 / 做得着 / 说得住`), maintenance, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-05-64faa4a2`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/write_methods_experiments.py` — Deterministic partial-result initializer (`init-partial`), multi-source experimental record/config/log scaffold builder (`scaffold`), untruncated reading-pack exporter (`dump-sections --out-md`), lexical & context anchor search (`search`, `anchor --context N`), deterministic 6-pillar & config-to-prose parameter validator (`validate --auto-repair --out-md --out-params-csv --out-steps-csv`), and contract compiler (`compile --scaffold`).
- `references/methods-experiments-schema.md` — Field dictionary for `manuscript_text`, `protocol_steps`, `experimental_setup`, `parameter_table`, `datasets_and_splits`, `baseline_controls`, `reproducibility_and_limitations`, and `author_followup_questions`.
- `references/runtime.md` — Runtime contract adaptation (`case_id`, `output_contract`, `init-partial`, `compile`) and failure/degradation handling.
- `references/evaluation-rubric.md` — 12-item quality checklist, baseline-vs-Skill value boundary comparison, and 6-pillar reproducibility benchmark.
- `templates/methods-experiments-template.json` — Reusable skeleton template for authoring `methods_experiments.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated Methods & Experiments JSON output on the synthetic catalysis config/log/note fixture (labeled `synthetic_example_only: true`).
- `examples/sample-methods-experiments.md` — Complete rendered Markdown Methods & Experiments report on the synthetic fixture.

## 2. Quick Start & Local Verification

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/write_methods_experiments.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Build the unified multi-source experimental scaffold from /input (configs, logs, scripts, notes)
python scripts/write_methods_experiments.py scaffold /input \
  --out /app/work/scaffold.json --case-id "synthetic-methods-exp-example-01"

# 2. Export the 100% untruncated experimental records & detected parameter conflict pack
python scripts/write_methods_experiments.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md

# 3. Validate Agent-authored Methods & Experiments (with --auto-repair) and emit Markdown + CSV views
python scripts/write_methods_experiments.py validate \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/methods_experiments.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-md /app/output/methods_and_experiments.md \
  --out-params-csv /app/output/parameter_table.csv \
  --out-steps-csv /app/output/protocol_steps.csv \
  --report /app/output/validation_report.json

# 4. Compile validated draft into the exact output_contract required by /input/case.json
python scripts/write_methods_experiments.py compile \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/methods_experiments.json \
  --case examples/minimal-case.json \
  --out /app/output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Wet-lab synthesis and reaction protocols, materials characterization, computational/ML training & evaluation pipelines, and clinical/biomedical experimental sections.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-05-64faa4a2`.
