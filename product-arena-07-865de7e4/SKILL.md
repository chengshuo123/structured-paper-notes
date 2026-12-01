---
name: latex-writing-compiler
description: Author, migrate, debug, and reproducibly compile scientific LaTeX projects (.tex, .bib, .cls, .sty) with static syntax/formula/table/citation verification, root-cause compiler log parsing, multi-pass native PDF compilation, and PyMuPDF PNG page preview rendering across JSON, Markdown, and CSV. Use this Skill whenever a user or evaluation task asks to write or repair LaTeX source code, adapt a manuscript to a journal/conference/thesis template, fix undefined references or BibTeX/Biber citations, format multi-line equations or three-line booktabs tables without overflow, or produce an editable .tex deliverable with a verified PDF and PNG visual preview.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing and PNG preview rendering; system TeX Live / MiKTeX (pdflatex, xelatex, lualatex, bibtex, biber) for native multi-pass TeX compilation.
---

# Reproducible Scientific LaTeX Authoring, Repair & Compilation Workflow (`latex-writing-compiler` v3.0)

Deliver **clean, editable, template-compliant LaTeX source files (`.tex` + `.bib` + any subfiles)**, **static & dynamic root-cause compiler diagnostics**, **real compiled PDF + rendered 150-DPI PNG page previews**, and **source-anchored change logs** across **JSON, Markdown, and CSV**. Never deliver a screenshot or an uncompilable snippet instead of a complete, maintainable `.tex` project; never mask wide-table overflow with extreme `\resizebox` distortion when column wrapping (`p{...}` / `tabularx`) is appropriate; and never alter scientific numbers, equation symbols, or citation keys from the supplied source material.

This Skill directly solves the four core requirements of **写作13｜LaTeX 写作与编译：学术写作：完成产物，也保留来源** (`product-arena-07-865de7e4`):

1. **编译得通 (Multi-Pass Convergence & Root-Cause Log Diagnosis)**: `latex_toolkit.py scaffold`, `build-pdf`, and `validate` inspect the full project tree (main `.tex`, `\input`/`\include` subfiles, `.cls`/`.sty`/`.bst` template files, `.bib` databases, and figure assets), check balanced environments/braces/inline-math delimiters, flag unescaped `%` in table rows and column-count mismatches, auto-select the right engine (`xelatex` for CJK/`fontspec`/`ctex`, `pdflatex` otherwise) and bibliography tool (`biber` for `biblatex`, `bibtex` otherwise), run the full multi-pass sequence (`engine -> bibtex/biber -> engine -> engine`), parse `.log`/`.blg` files to pinpoint exact `file:line:message` errors beyond the first cascade error, and render 150-DPI PNG page previews (`/app/output/preview_page_0001.png`) for visual inspection.
2. **改得对 (Formula, Booktabs Table, Cross-Reference & Template Slot Fidelity)**: Deterministically audits that every `\ref{}` / `\eqref{}` / `\cref{}` / `\autoref{}` matches a defined `\label{}`, every `\cite*` matches an entry in `.bib` (or `\bibitem`), every required template slot (`\documentclass`, `\title`, `\author`, `abstract`, ordered packages with `hyperref` near the end before `cleveref`) is satisfied, and every numeric value, equation symbol, and table cell traces back verbatim to the input source anchors (`evidence_anchors`).
3. **交得可用 (Editable `.tex` / `.bib` Deliverables + Real PDF/PNG Previews)**: Automatically writes clean, editable `/app/output/main.tex` (plus `/app/output/references.bib` and any `extra_files` subfiles), copies supporting `.cls`/`.sty`/figure assets into `/app/output`, compiles `/app/output/main.pdf`, renders `/app/output/preview_page_0001.png` via PyMuPDF, and records every modification in `error_diagnosis_and_fixes[]` / `latex_change_log.csv`.
4. **复现得了 (Reproducible Build Manifest)**: Records `build_manifest` (`tex_engine`, `engine_version`, `bib_tool`, `compile_mode`, `native_compile_succeeded`, `compile_sequence`, `pass_count`, `documentclass`, `loaded_packages`, `output_tex_path`, `output_pdf_path`, `preview_png_paths`, `log_error_count`, `log_warning_count`, and `source_sha256`) so any researcher or automated grader can reproduce the exact same PDF.

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, inspect `/input/case.json`, `/input/task.md`, and all files under `/input` (`.tex`, `.bib`, `.cls`, `.sty`, `.md`, `.json`, `.xml`, `.docx`, or `.pdf`). Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always invoke helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before parsing or compiling TeX files, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

### Step 1B: Explicit Status & Boundary Discipline
- `success`: Source compiles cleanly (`native_compile_succeeded: true` when TeX is installed), zero unresolved `\ref`/`\cite`, all numbers/equations/tables verified against source anchors.
- `partial`: Honest partial deliverable (e.g., missing external template `.cls`, missing figure asset, or TeX engine unavailable so only static check + preview ran); record exact limits in `uncertainty_and_gaps`.
- `missing_material` / `conflicting` / `unreadable`: Explicitly mark missing `.cls`/`.sty`/figure files, conflicting numbers between prose and tables, or corrupted inputs in `uncertainty_and_gaps` rather than inventing data.

---

## 2. Parse the Input Project/Manuscript & Build the LaTeX Scaffold (`scaffold.json`)

### Step 2A: If `/input` contains a reference PDF, parse it first
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/paper.pdf --out /app/work/parsed --ocr auto --time-budget 180
```
(If a PDF was parsed, you may pass `/input,/app/work/parsed/document.json` to `scaffold` so both `.tex` files and PDF page anchors are indexed together.)

### Step 2B: Build the unified LaTeX & source scaffold (`scaffold.json`)
`latex_toolkit.py scaffold` recursively indexes a directory (`/input`) or a comma-separated list of files (`.tex`, `.bib`, `.cls`, `.sty`, `.md`, `.json`, `.xml`, `.docx`, or parsed PDF `document.json`):

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py scaffold /input \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` automatically identifies the main `.tex` file (`\documentclass`), subfiles (`\input`/`\include`), template files (`.cls`/`.sty`/`.bst`), extracts all source blocks (`anchors[]`), inventories defined `\label{...}`, referenced `\ref{...}`/`\eqref{...}`/`\cref{...}`, cited `\cite*{...}`, defined BibTeX keys, recommends the TeX engine (`xelatex` vs `pdflatex`) and bib tool (`biber` vs `bibtex`), and runs a full static syntax audit (`static_latex_diagnostics`: unclosed environments, mismatched braces, unbalanced `$`, unescaped `%` in table rows, tabular column-count overflows, `hyperref` load-order warnings, and missing `\input`/figure files).

---

## 3. Read Full Untruncated Sources, Author/Repair the LaTeX Project & Test-Compile

Export the **100% untruncated text** of all supplied source files, `.tex` fragments, `.bib` entries, and static diagnostics into `/app/work/sections_full.md`:

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
```

Read `/app/work/sections_full.md` completely (do not guess from filenames or summaries). If you want to test-compile an existing or draft `.tex` file directly and inspect parsed `.log`/`.blg` diagnostics before writing JSON, run:

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py build-pdf /app/work/draft_main.tex \
  --bib /app/work/references.bib \
  --assets-dir /input \
  --out-dir /app/work/build_test
```

Author or repair the complete LaTeX project and structured metadata in `/app/work/latex_project.json` (following `templates/latex-template.json` and `references/latex-schema.md`), including:
1. **`latex_source`**: Complete, modular, compilable LaTeX code (`main_tex_filename`: `"main.tex"`, `main_tex_content`, `bib_filename`: `"references.bib"`, `bib_content`, and optional `extra_files` dict for multi-file `\input{sections/...}` projects).
2. **`build_manifest`** (`编译得通 & 复现得了`): Engine (`pdflatex` / `xelatex` / `lualatex`), bib tool (`bibtex` / `biber`), ordered multi-pass commands, convergence status, and output artifact paths (`/app/output/main.tex`, `/app/output/references.bib`, `/app/output/main.pdf`, `/app/output/preview_page_0001.png`).
3. **`element_verification`** (`改得对`):
   - `equations`: Verified equations (`eq_id`, `label`, `latex_snippet`, `symbol_and_meaning_alignment`, `evidence_anchors`).
   - `tables_and_floats`: Verified booktabs tables/figures (`float_id`, `label`, `caption`, `column_spec`, `no_overflow_verified`: `true`, `evidence_anchors`).
   - `cross_references_and_citations`: Populated/verified by `validate` (`unresolved_refs`: `[]`, `unresolved_citations`: `[]`, `all_converged`: `true`).
4. **`error_diagnosis_and_fixes`**: Root-cause classification (`fix_id`, `file_or_anchor`, `error_category`, `symptom`, `root_cause`, `fix_applied`, `original_snippet`, `repaired_snippet`, `evidence_anchors`).
5. **`uncertainty_and_gaps`**: Any missing template `.cls`/`.sty`, missing figure file, unverified citation metadata, or manual confirmation item.

---

## 4. Validate Syntax, Cross-References & Native Compilation, Materialize `.tex`/`.pdf`/`.png`, and Compile to `output_contract`

### Step 4A: Run deterministic validation (with `--auto-repair`), native multi-pass compilation, and report export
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
- `validate --auto-repair --out-dir /app/output` deterministically:
  1. Checks balanced `\begin{...}`/`\end{...}` environments, curly braces, inline `$` math delimiters, unescaped `%` in table rows, tabular column counts, and `hyperref` load order across `main_tex_content` and any `extra_files`.
  2. Verifies zero unresolved `\ref`/`\eqref`/`\cref` labels and zero unresolved `\cite*` keys against `bib_content` (or `\bibitem`).
  3. Verifies every `evidence_anchors` quote exists verbatim in `scaffold.json`, auto-aligning off-by-one `anchor_id`s when uniquely matched (`len >= 10`) and expanding ellipsis quotes.
  4. Writes `/app/output/main.tex`, `/app/output/references.bib`, and any `extra_files`, copies supporting `.cls`/`.sty`/figure assets, runs the native TeX compiler (`pdflatex`/`xelatex` + `bibtex`/`biber` multi-pass) and parses `.log`/`.blg`. **If native TeX is installed and compilation fails, `validate` exits non-zero with exact `file:line` errors** — fix the root cause in `latex_project.json` and re-run `validate` until `valid: true` and `native_compile_succeeded: true`!
  5. Renders 150-DPI PNG previews (`/app/output/preview_page_0001.png`, ...) via PyMuPDF for visual layout inspection.

### Step 4B: Compile validated LaTeX project into `/app/output/result.json`
```sh
python /skills/weekly-skill/scripts/latex_toolkit.py compile \
  --scaffold /app/work/scaffold.json \
  --project /app/work/latex_project.json \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 5. Minimal Interface Example

A synthetic interface example demonstrating broken-to-fixed LaTeX repair (fixing unescaped `%` in a booktabs table header, closing an unclosed `equation` environment, resolving an undefined `\ref{tab:catal}` and missing BibTeX entry, and compiling to PDF + PNG preview) is provided in `examples/minimal-case.json`, `templates/latex-template.json`, `examples/sample-output.json`, and `examples/sample-latex-report.md`.
