# Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/latex_toolkit.py`, and `templates/latex-template.json` relative to `SKILL.md`).
- **Input root**: `/input/case.json`, `/input/task.md`, and all `.tex`, `.bib`, `.cls`, `.sty`, `.bst`, `.md`, `.json`, `.xml`, `.docx`, or `.pdf` files under `/input` (indexed recursively).
- **Workspace**: `/app/work` (`scaffold.json`, `sections_full.md`, `latex_project.json`, `build_test/`).
- **Deliverable root**: `/app/output/result.json`, editable `/app/output/main.tex`, `/app/output/references.bib`, compiled `/app/output/main.pdf`, rendered `/app/output/preview_page_0001.png`, `/app/output/latex_build_report.md`, and `/app/output/latex_change_log.csv`.
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time. Always run `latex_toolkit.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`.

## 2. Adapting to `output_contract` via `init-partial`, `build-pdf`, `validate --out-dir`, and `compile`

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/latex_toolkit.py init-partial --case /input/case.json --out /app/output/result.json
   ```
2. **Project Scaffold & Static Diagnostics (`scaffold` + `dump-sections`)**:
   ```sh
   python /skills/weekly-skill/scripts/latex_toolkit.py scaffold /input --out /app/work/scaffold.json --case-id "<case_id>"
   python /skills/weekly-skill/scripts/latex_toolkit.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   ```
3. **Standalone Compile Check (`build-pdf`, optional during iterative repair)**:
   ```sh
   python /skills/weekly-skill/scripts/latex_toolkit.py build-pdf /app/work/draft_main.tex \
     --bib /app/work/references.bib --assets-dir /input --out-dir /app/work/build_test
   ```
4. **Validation, Native Multi-Pass PDF/PNG Compilation & Report Export (`validate --auto-repair --out-dir /app/output`)**:
   ```sh
   python /skills/weekly-skill/scripts/latex_toolkit.py validate \
     --scaffold /app/work/scaffold.json \
     --project /app/work/latex_project.json \
     --case /input/case.json \
     --auto-repair \
     --out-dir /app/output \
     --out-md /app/output/latex_build_report.md \
     --out-changes-csv /app/output/latex_change_log.csv \
     --report /app/output/validation_report.json
   ```
5. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/latex_toolkit.py compile \
     --scaffold /app/work/scaffold.json \
     --project /app/work/latex_project.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```

## 3. Handling Compiler Failures, Missing Templates & Engine Selection

- **CJK / `fontspec` / `ctex`**: `latex_toolkit.py` automatically recommends `xelatex` when CJK characters or `xeCJK`/`ctex`/`fontspec`/`unicode-math` are detected, and `biber` when `biblatex` is used without `backend=bibtex`.
- **Native Compile Failure**: If TeX is installed and a pass exits non-zero, `validate` fails cleanly with parsed `file:line:message` errors from `.log`/`.blg` (`compile_mode: "tex_compile_failed"`). Fix the root cause and re-run `validate`.
- **Missing External Assets**: If a required `.cls`, `.sty`, or figure file is missing from `/input`, record it in `uncertainty_and_gaps` with `status: "partial"` or `"missing_material"` instead of fabricating assets.
