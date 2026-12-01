# `latex-writing-compiler` (v3.0) — Reproducible Scientific LaTeX Authoring, Repair & Compilation Skill

Target challenge: **写作13｜LaTeX 写作与编译：学术写作：完成产物，也保留来源** (`product-arena-07-865de7e4`).
Public GitHub Repository: `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-07-865de7e4` (License: MIT).

This directory contains a reusable Agent Skill (`SKILL.md`), a reusable JSON template (`templates/latex-template.json`), deterministic local Python utilities (`scripts/parse_pdf.py`, `scripts/latex_toolkit.py`), a self-inspection checklist & LaTeX root-cause error taxonomy (`references/evaluation-rubric.md`), and complete illustrative sample outputs (`examples/sample-output.json`, `examples/sample-latex-report.md`) for authoring, migrating, debugging, and compiling scientific **LaTeX projects (`.tex`, `.bib`, `.cls`, `.sty`)** into verified `.tex` source files, real compiled `.pdf` outputs, and 150-DPI `.png` visual page previews.

> **Notice**: This package is a Skill-authoring deliverable. It contains no precomputed answers to official platform evaluation cases, no hidden test cases, and no fabricated benchmark scores. All formal cases are supplied by the evaluation platform at runtime.

## 1. Directory Layout (13 UTF-8 Text Files)

- `SKILL.md` — Primary Agent Skill instructions with valid YAML frontmatter (`name`, `description`, `compatibility`).
- `README.md` — Installation, CLI usage, four-pillar architecture (`编译得通 / 改得对 / 交得可用 / 复现得了`), maintenance, and limitations.
- `requirements.txt` — Python runtime dependencies (`PyMuPDF>=1.24,<1.27`).
- `GITHUB_URL.txt` — Public GitHub subdirectory URL (`https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-07-865de7e4`) and entry file (`SKILL.md`).
- `scripts/parse_pdf.py` — Column-aware scientific PDF parser emitting physical page coordinates, reading order, section headers, tables, and optional page PNG/SVG renders.
- `scripts/latex_toolkit.py` — Deterministic partial-result initializer (`init-partial`), recursive multi-file LaTeX project scaffold & static syntax/math/table/hyperref/label/citation auditor (`scaffold`), untruncated source pack exporter (`dump-sections --out-md`), lexical search (`search`), standalone multi-pass TeX compiler & log parser (`build-pdf`), full validator + PDF/PNG compiler (`validate --auto-repair --out-dir`), and contract compiler (`compile --scaffold`).
- `references/latex-schema.md` — Field dictionary for `latex_source`, `build_manifest`, `element_verification`, and `error_diagnosis_and_fixes`.
- `references/runtime.md` — Runtime contract adaptation (`case_id`, `output_contract`, `init-partial`, `build-pdf`, `compile`) and failure/degradation handling.
- `references/evaluation-rubric.md` — Self-inspection checklist, baseline-vs-Skill value boundary comparison, and LaTeX root-cause repair taxonomy.
- `templates/latex-template.json` — Reusable skeleton template for authoring `latex_project.json`.
- `examples/minimal-case.json` — Explicitly labeled synthetic interface example showing the input/output contract.
- `examples/sample-output.json` — Complete validated LaTeX project JSON output on the synthetic catalysis TeX repair fixture (labeled `synthetic_example_only: true`).
- `examples/sample-latex-report.md` — Complete rendered Markdown LaTeX build & repair report on the synthetic fixture.

## 2. Quick Start & Local Verification

```sh
# 0. Initialize an immediate honest partial result.json matching /input/case.json
python scripts/latex_toolkit.py init-partial --case /input/case.json --out /app/output/result.json

# 1. Build the recursive LaTeX project scaffold and run static syntax/table/math/reference diagnostics
python scripts/latex_toolkit.py scaffold /input \
  --out /app/work/scaffold.json --case-id "synthetic-latex-example-01"

# 2. Export the 100% untruncated LaTeX source & static diagnostic pack
python scripts/latex_toolkit.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md

# 3. (Optional) Direct multi-pass TeX compilation test + log diagnostics
python scripts/latex_toolkit.py build-pdf /app/work/draft_main.tex \
  --bib /app/work/references.bib --assets-dir /input --out-dir /app/work/build_test

# 4. Validate repaired LaTeX project, compile main.tex -> main.pdf -> preview_page_0001.png, and emit Markdown + CSV
python scripts/latex_toolkit.py validate \
  --scaffold /app/work/scaffold.json \
  --project /app/work/latex_project.json \
  --case examples/minimal-case.json \
  --auto-repair \
  --out-dir /app/output \
  --out-md /app/output/latex_build_report.md \
  --out-changes-csv /app/output/latex_change_log.csv \
  --report /app/output/validation_report.json

# 5. Compile validated project into the exact output_contract required by /input/case.json
python scripts/latex_toolkit.py compile \
  --scaffold /app/work/scaffold.json \
  --project /app/work/latex_project.json \
  --case examples/minimal-case.json \
  --out /app/output/result.json
```

## 3. Scope, Limitations & Maintenance

- **Applicable Scope**: Journal and conference LaTeX templates (`article`, `IEEEtran`, `acmart`, `elsarticle`, `revtex4-2`, `ctexart`), multi-file `\input`/`\include` thesis projects, complex `amsmath` equations, `booktabs`/`tabularx` tables, and BibTeX/Biber bibliographies.
- **Honest Degradation**: When a native TeX distribution (`pdflatex`/`xelatex`/`lualatex`) is installed, native compilation failure is surfaced as a hard validation error with parsed `.log`/`.blg` `file:line` diagnostics. In minimal environments without TeX binaries, `compile_mode` is explicitly reported as `tex_unavailable_preview_only` and a labeled PyMuPDF preview PDF + PNG is rendered without falsely claiming native TeX compilation.
- **License & Maintenance**: Released under the MIT License at `https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-07-865de7e4`.
