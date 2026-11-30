# `literature-kg-builder` (v2.5) — Multi-Paper Scientific Literature Knowledge Graph Extraction, Alias Alignment & Graph Query Skill

Target challenge: **阅读15｜文献知识图谱构建：科研阅读：回答问题，也给出依据** (`product-arena-10-760d1a0b`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-10-760d1a0b` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/kg-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/kg_builder.py`), a 12-item quality checklist & multi-paper alignment benchmark (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-kg.md`) for building verifiable, queryable **Literature Knowledge Graphs** (`sources` + `entities` + `relations` + `entity_alignments` + `queries`) across **multi-paper JATS JSON/XML packages (`corpus-manifest.json`, `material.json`, `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`), PDFs, DOCX, and Markdown**.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`抽得准 / 连得对 / 对得齐 / 查得到回得去`), multi-paper provenance boundaries, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-10-760d1a0b`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/kg_builder.py` — Deterministic partial-result initializer (`init-partial`), multi-paper corpus scaffold builder (`scaffold`), untruncated multi-paper section pack exporter (`dump-sections --out-md`), lexical & context paragraph search (`search`, `anchor --context N`), live graph query engine (`query`), deterministic KG validator (`validate --auto-repair --out-md --out-nodes-csv --out-edges-csv`), and contract compiler (`compile --scaffold`).
- `references/kg-schema.md` — Field dictionary for `sources`, `entities`, `relations`, `entity_alignments`, `queries`, and `incremental_update_log`.
- `references/runtime.md` — Multi-paper input adaptation (`corpus-manifest.json`, `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`), `init-partial`, `compile`, and failure handling.
- `references/evaluation-rubric.md` — 12-item quality checklist, baseline-vs-Skill value boundary analysis, and reusable multi-paper entity/relation/alignment benchmark.
- `templates/kg-template.json` — Reusable skeleton template for authoring `kg.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic multi-paper interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated multi-paper Literature Knowledge Graph JSON output (labeled `synthetic_example_only: true`).
- `examples/sample-kg.md` — Complete rendered Markdown Knowledge Graph report on the synthetic two-paper catalysis corpus.

## 2. Quick Start & Multi-Paper Workflow

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/kg_builder.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Build the unified multi-paper scaffold from /input (or parsed PDF / JATS JSON / XML / DOCX)
python scripts/kg_builder.py scaffold /input \
  --out /app/work/scaffold.json --case-id "synthetic-kg-example-01"

# 2. Export the 100% untruncated multi-paper section & paragraph pack
python scripts/kg_builder.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md

# 3. Validate Agent-authored kg.json (with --auto-repair) and export Markdown + Node/Edge CSVs
python scripts/kg_builder.py validate \
  --scaffold /app/work/scaffold.json \
  --kg /app/work/kg.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-md /app/output/knowledge_graph.md \
  --out-nodes-csv /app/output/kg_entities.csv \
  --out-edges-csv /app/output/kg_relations.csv \
  --report /app/output/validation_report.json

# 4. Execute live subgraph queries over the validated Knowledge Graph
python scripts/kg_builder.py query --kg /app/work/kg.json --entity "Pt-In/CeO2"

# 5. Compile validated Knowledge Graph into the exact output_contract required by /input/case.json
python scripts/kg_builder.py compile \
  --scaffold /app/work/scaffold.json \
  --kg /app/work/kg.json \
  --case examples/minimal-case.json \
  --out /app/output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Multi-paper or single-paper scientific corpora in JATS JSON/XML (`corpus-manifest.json`, `material.json`, `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`), PDF, DOCX, or Markdown.
- **Known Limitations**:
  - JATS paragraph corpora do not carry PDF page numbers (`page_basis: "unpaginated"`); `page` is strictly kept `null` and traced via `source_id` + `paragraph_id`.
  - Inline formulas/subscripts linearized in JSON can be cross-checked against `secondary-publisher.xml`; unprovided raw images, supplements, or clinical datasets are marked `not_reported`.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-10-760d1a0b`.
