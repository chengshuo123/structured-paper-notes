# LaTeX Authoring & Compilation Quality Checklist, Root-Cause Error Taxonomy & Benchmark

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic LaTeX project fixtures. They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Quality Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can verify any LaTeX authoring and compilation output against the four core dimensions of **写作13｜LaTeX 写作与编译** (`product-arena-07-865de7e4`):

| Dimension | Check ID | Verification Criterion | Machine Check in `latex_toolkit.py` | Pass Requirement |
|---|---|---|---|---|
| **编译得通** (Environment & Brace Balance) | `TEX-CHK-01` | All `\begin{...}` / `\end{...}` environments and non-escaped curly braces `{...}` are balanced after stripping comments. | `analyze_latex_syntax_and_refs` in `validate_latex_project`. | `syntax_valid == True` (`0` unclosed environments or braces). |
| **编译得通** (Cross-Ref & BibTeX Convergence) | `TEX-CHK-02` | Every `\ref{}` / `\eqref{}` matches a defined `\label{}`, and every `\cite{}` matches a defined key in `.bib` or `\bibitem`. | `unresolved_refs == []` and `unresolved_citations == []`. | `0` undefined references or citations (`?` markers eliminated). |
| **改得对** (Equation, Table & Fact Fidelity) | `TEX-CHK-03` | Equations (`amsmath`), three-line tables (`booktabs`), and quantitative claims preserve 100% of numbers/symbols from the source anchors without overflow. | `element_verification` and `check_evidence_list`. | 100% verbatim source anchor traceability. |
| **交得可用** (Editable `.tex` + PDF/PNG Previews) | `TEX-CHK-04` | Clean `main.tex`, `references.bib`, compiled `main.pdf`, and 150-DPI `preview_page_0001.png` are materialized in `/app/output`. | `compile_latex_to_pdf_and_png` & PDF page count check. | Editable `.tex` + non-empty `.pdf` + rendered `.png` preview all present. |
| **复现得了** (Build Manifest & Root-Cause Log) | `TEX-CHK-05` | `build_manifest` records engine, multi-pass sequence, and loaded packages, while `error_diagnosis_and_fixes` documents every root-cause fix. | `build_manifest` and `error_diagnosis_and_fixes` completeness check. | Complete reproducible build specification. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `latex-writing-compiler`

| Failure Mode on LaTeX Projects | Unassisted Baseline Agent | Agent with `latex-writing-compiler` (`latex_toolkit.py`) |
|---|---|---|
| **Stopping at first compiler cascade error (`编译不通`)** | Fixes only line 12 while leaving unclosed `\begin{equation}` and unescaped `%` inside a table row on line 38. | `scaffold` runs a full-file static AST/regex pass (`static_latex_diagnostics`) catching all unclosed environments, unescaped characters, and missing labels in one shot. |
| **Unresolved `[?]` citations and `??` references (`改不对`)** | Runs `pdflatex` once without `bibtex` + 2nd/3rd pass, or cites `\cite{chen2025}` when `.bib` defines `chen2025catal`. | Cross-checks `cited_keys` against `defined_bib_keys` and runs the 4-step `pdflatex -> bibtex -> pdflatex -> pdflatex` convergence sequence. |
| **Delivering uncompilable fragments without visual preview (`交不可用`)** | Pastes a raw code block in JSON without writing `/app/output/main.tex`, `/app/output/main.pdf`, or PNG page renders. | `validate --out-dir /app/output` writes `main.tex`, `references.bib`, `main.pdf`, and 150-DPI `preview_page_0001.png` automatically. |
