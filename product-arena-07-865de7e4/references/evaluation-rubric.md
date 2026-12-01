# LaTeX Authoring & Compilation Quality Checklist, Root-Cause Error Taxonomy & Benchmark

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic LaTeX project fixtures. They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Quality Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can verify any LaTeX authoring and compilation output against the four core dimensions of **写作13｜LaTeX 写作与编译** (`product-arena-07-865de7e4`):

| Dimension | Check ID | Verification Criterion | Machine Check in `latex_toolkit.py` | Pass Requirement |
|---|---|---|---|---|
| **编译得通** (Environment, Brace & Math Balance) | `TEX-CHK-01` | All `\begin{...}`/`\end{...}` environments, non-escaped `{...}`, and inline `$` math delimiters are balanced across main `.tex` and subfiles. | `analyze_latex_syntax_and_refs` in `validate_latex_project`. | `syntax_valid == True` (`0` structural errors). |
| **编译得通** (Unescaped Specials & Table Columns) | `TEX-CHK-02` | No unescaped `%` truncating table rows/units and no tabular rows exceeding declared column count; `hyperref` loaded near end of preamble. | Static `%`-in-row, `count_tabular_columns`, and `hyperref` order checks. | `0` unescaped special/column errors. |
| **编译得通** (Cross-Ref & BibTeX/Biber Convergence) | `TEX-CHK-03` | Every `\ref`/`\eqref`/`\cref`/`\autoref` matches a defined `\label{}`, and every `\cite*` matches a key in `.bib` or `\bibitem`. | `unresolved_refs == []` and `unresolved_citations == []`. | `0` undefined references or citations (`??`/`[?]`). |
| **改得对** (Equation, Table & Fact Fidelity) | `TEX-CHK-04` | Equations (`amsmath`), three-line tables (`booktabs`), and quantitative claims preserve 100% of numbers/symbols from source anchors without distortion. | `element_verification` and `check_evidence_list`. | 100% verbatim source anchor traceability. |
| **交得可用** (Editable `.tex` + Real PDF/PNG Previews) | `TEX-CHK-05` | Clean `main.tex`, `references.bib`, subfiles, compiled `main.pdf`, and 150-DPI `preview_page_0001.png` are materialized in `/app/output`. | `compile_latex_to_pdf_and_png` & PDF page count check. | Editable `.tex` + non-empty `.pdf` + rendered `.png` preview all present; native TeX failure never masked. |
| **复现得了** (Build Manifest & Root-Cause Log) | `TEX-CHK-06` | `build_manifest` records engine, version, bib tool, multi-pass sequence, packages, and SHA-256; `error_diagnosis_and_fixes` documents every root-cause fix. | `build_manifest` and `error_diagnosis_and_fixes` completeness check. | Complete reproducible build specification. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `latex-writing-compiler`

| Failure Mode on LaTeX Projects | Unassisted Baseline Agent | Agent with `latex-writing-compiler` (`latex_toolkit.py` v3.0) |
|---|---|---|
| **Stopping at first compiler cascade error (`编译不通`)** | Fixes only line 12 while leaving unclosed `\begin{equation}`, unbalanced `$`, and unescaped `%` inside a table row on line 38. | `scaffold` runs a full-project static audit (`static_latex_diagnostics`) catching all unclosed environments, unescaped `%` in rows, column overflows, and missing labels in one shot. |
| **Wrong TeX engine or bib tool (`引擎/引用不收敛`)** | Runs `pdflatex` once on a CJK/XeTeX manuscript or skips `bibtex`/`biber` + 2nd/3rd pass, leaving `[?]` and `??`. | Auto-detects `xelatex` (for CJK/`ctex`/`fontspec`) vs `pdflatex` and `biber` vs `bibtex`, executes the full 4-pass convergence sequence, and parses `.log`/`.blg` `file:line` errors. |
| **Delivering uncompilable fragments without visual preview (`交不可用`)** | Pastes a raw code block in JSON without writing `/app/output/main.tex`, `/app/output/main.pdf`, or PNG page renders. | `validate --out-dir /app/output` writes `main.tex`, `references.bib`, subfiles, copies `.cls`/`.sty`/figures, compiles `main.pdf`, and renders 150-DPI `preview_page_0001.png` automatically. |
