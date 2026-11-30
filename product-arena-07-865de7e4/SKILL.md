---
name: latex-writing-compiler
description: Author, migrate, debug, and reproducibly compile scientific LaTeX projects (.tex, .bib, .cls, .sty) with static syntax/formula/table/citation verification, root-cause compiler log parsing, real PDF compilation, and PyMuPDF PNG page preview rendering across JSON, Markdown, and CSV. Use this Skill whenever a user or evaluation task asks to write or repair LaTeX source code, adapt a manuscript to a journal/conference/thesis template, fix undefined references or BibTeX citations, format multi-line equations or three-line booktabs tables without overflow, or produce an editable .tex deliverable with a verified PDF and PNG visual preview.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing and PNG preview rendering; system TeX Live / MiKTeX (pdflatex, xelatex, lualatex, latexmk, bibtex) for full TeX compilation with automatic PyMuPDF visual PDF/PNG fallback when TeX binaries are absent.
---

# Reproducible Scientific LaTeX Authoring, Repair & Compilation Workflow (`latex-writing-compiler` v2.5)

Deliver **clean, editable, template-compliant LaTeX source files (`.tex` + `.bib`)**, **static & dynamic compilation diagnostics**, **real compiled PDF + rendered PNG page previews**, and **source-anchored change logs** across **JSON, Markdown, and CSV**. Never deliver a screenshot or an uncompilable snippet instead of a complete, maintainable `.tex` project, never mask wide-table overflow with extreme `\resizebox` distortion when column wrapping (`p{...}` / `tabularx`) is appropriate, and never alter scientific numbers, equation symbols, or citation keys from the supplied source material.

This Skill directly solves the four core requirements of **写作13｜LaTeX 写作与编译：学术写作：完成产物，也保留来源** (`product-arena-07-865de7e4`):

1. **编译得通 (Multi-Pass Convergence & Root-Cause Log Diagnosis)**: `latex_toolkit.py build-pdf` and `validate` inspect the TeX project structure (main `.tex`, `\input`/`\include` subfiles, `.cls`/`.sty` template files, `.bib` bibliography), check balanced environments/braces/math delimiters, run the reproducible multi-pass build sequence (`pdflatex/xelatex -> bibtex -> pdflatex -> pdflatex`), parse `.log`/`.blg` files to pinpoint exact `file:line:error_type:root_cause` diagnostics beyond the first cascade error, and render 150-DPI PNG page previews (`/app/output/preview_page_0001.png`) for visual layout verification.
2. **改得对 (Formula, Booktabs Table, Cross-Reference & Template Slot Fidelity)**: Deterministically audits that every `\ref{}` / `\eqref{}` matches a defined `\label{}`, every `\cite{}` matches an entry in `.bib` (or `\bibitem`), every required template slot (`\documentclass`, `\title`, `\author`, `abstract`, required packages like `amsmath`, `booktabs`, `graphicx`, `hyperref` loaded last) is satisfied, and every numeric value, equation symbol, and table cell traces back verbatim to the input source anchors (`evidence_anchors`).
3. **交得可用 (Editable `.tex` / `.bib` Deliverables + Real PDF/PNG Previews)**: Automatically writes the clean, editable `/app/output/main.tex` (and `/app/output/references.bib` when applicable), compiles `/app/output/main.pdf`, renders `/app/output/preview_page_0001.png` via PyMuPDF, and records every modification in `change_log[]`.
4. **复现得了 (Reproducible Build Manifest)**: Records `build_manifest` (`tex_engine`, `compile_sequence`, `pass_count`, `cls_and_packages`, `tex_distribution_status`, `output_tex_path`, `output_pdf_path`, `preview_png_paths`, and `source_sha256`) so any researcher or automated grader can reproduce the exact same PDF.

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, inspect `/input/case.json`, `/input/task.md`, and all files under `/input` (`.tex`, `.bib`, `.cls`, `.sty`, `.md`, `.json`, `.docx`, or `.pdf`). Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always invoke helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before parsing or compiling TeX files, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 2. Parse the Input Project/Manuscript & Build the LaTeX Scaffold (`scaffold.json`)

### Step 2A: If `/input` contains a reference PDF, parse it first
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/paper.pdf --out /app/work/parsed --ocr auto --time-budget 180
```

### Step 2B: Build the unified LaTeX & source scaffold (`scaffold.json`)
`latex_toolkit.py scaffold` accepts a directory (`/input`) or a single `.tex`/`.md`/`.json`/`.docx` file:

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py scaffold /input \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` indexes every `.tex`, `.bib`, `.cls`, `.sty`, `.md`, and `.json` file in `/input`, extracts all source paragraphs/blocks (`anchors[]`), inventories defined `\label{...}`, referenced `\ref{...}` / `\eqref{...}`, cited `\cite{...}`, defined BibTeX keys in `.bib`, and runs an immediate static syntax audit (`static_latex_diagnostics`: unclosed environments, mismatched braces, unescaped `%`/`&`/`_` in table cells, or hyperref load-order issues).

---

## 3. Read Full Untruncated Sources, Author/Repair the LaTeX Project & Compile PDF + PNG Previews

Export the **100% untruncated text** of all supplied source files, `.tex` fragments, `.bib` entries, and static diagnostics into `/app/work/sections_full.md`:

```sh
python /skills/weekly-skill/scripts/latex_toolkit.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
```

Author or repair the LaTeX source code and structured metadata in `/app/work/latex_project.json` (following `templates/latex-template.json` and `references/latex-schema.md`), including:
1. **`latex_source`**: Complete, modular, compilable LaTeX code (`main_tex_filename`: `"main.tex"`, `main_tex_content`, `bib_filename`: `"references.bib"`, `bib_content`, `documentclass`, `required_packages`).
2. **`build_manifest`** (`编译得通 & 复现得了`): Engine (`pdflatex` or `xelatex`), ordered multi-pass commands, convergence status, and output artifact paths (`/app/output/main.tex`, `/app/output/references.bib`, `/app/output/main.pdf`, `/app/output/preview_page_0001.png`).
3. **`element_verification`** (`改得对`):
   - `equations`: List of verified equations (`eq_id`, `label`, `latex_snippet`, `symbol_and_meaning_alignment`, `evidence_anchors`).
   - `tables_and_floats`: List of verified booktabs tables/figures (`float_id`, `label`, `caption`, `column_spec`, `no_overflow_verified`: `true`, `evidence_anchors`).
   - `cross_references_and_citations`: Verification that all `\ref{}`/`\eqref{}` resolve to defined `\label{}` and all `\cite{}` resolve to `.bib` keys (`unresolved_refs`: `[]`, `unresolved_citations`: `[]`).
4. **`error_diagnosis_and_fixes`** & **`change_log`**: Exact root-cause classification (`file`, `line_or_anchor`, `error_category`, `symptom`, `root_cause`, `fix_applied`, `original_snippet`, `repaired_snippet`).

---

## 4. Validate Syntax, Cross-References & Numbers, Materialize `.tex`/`.pdf`/`.png`, and Compile to `output_contract`

### Step 4A: Run deterministic validation (with `--auto-repair`), compile `.tex` -> `.pdf` -> `.png`, and export reports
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
  1. Checks balanced `\begin{...}` / `\end{...}` environments, math delimiters, and curly braces in `main_tex_content`.
  2. Verifies zero unresolved `\ref{}` / `\eqref{}` labels and zero unresolved `\cite{}` keys against `bib_content` (or `\bibitem`).
  3. Verifies that every numeric token and equation/table claim in `element_verification` and `error_diagnosis_and_fixes` traces verbatim to `scaffold.json`.
  4. Writes `/app/output/main.tex` and `/app/output/references.bib`, executes the TeX compiler (or PyMuPDF PDF/PNG preview generator if TeX binaries are absent in minimal containers) to produce `/app/output/main.pdf` and `/app/output/preview_page_0001.png`, and verifies that the generated PDF has `>= 1` non-empty page!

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

A synthetic interface example demonstrating broken-to-fixed LaTeX repair (fixing unescaped `%` in a table, resolving an undefined `\ref{tab:catal}` and missing BibTeX key, aligning a multi-line reaction equation, and compiling to PDF + PNG preview) is provided in `examples/minimal-case.json`, `templates/latex-template.json`, `examples/sample-output.json`, and `examples/sample-latex-report.md`.
