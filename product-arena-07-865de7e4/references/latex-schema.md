# Scientific LaTeX Authoring & Compilation — Field Dictionary, Error Taxonomy & Build Manifest Specification

This reference defines the schema (`latex_source`, `build_manifest`, `element_verification`, `error_diagnosis_and_fixes`, `uncertainty_and_gaps`) enforced by `latex-writing-compiler` (`scripts/latex_toolkit.py` v3.0).

## 1. Compilable LaTeX Source (`latex_source` — `交得可用`)

- `main_tex_filename` & `main_tex_content`: Complete, modular, directly compilable `.tex` file containing `\documentclass`, ordered `\usepackage` declarations (`hyperref` near the end of the preamble before `cleveref`), `\begin{document}` ... `\end{document}`, and properly escaped special characters (`\%`, `\&`, `\_`).
- `bib_filename` & `bib_content`: Complete BibTeX/BibLaTeX database covering every key cited via `\cite*` in `main_tex_content` (and any subfiles).
- `extra_files` (optional): Object mapping relative paths (e.g., `"sections/methods.tex"`) to UTF-8 text content for multi-file `\input`/`\include` projects.

---

## 2. Static & Dynamic Convergence Verification (`element_verification` — `改得对`)

- **Environment, Brace & Math Balance**: Every `\begin{env}` must match an `\end{env}` in LIFO order, all non-escaped `{` and `}` must balance, and inline `$` math delimiters must be even.
- **Tabular Integrity**: Unescaped `%` inside table rows and rows exceeding declared `tabular` column specs are rejected deterministically; `\resizebox` on tables triggers a warning in favor of `tabularx`/`p{...}`/`booktabs`.
- **Cross-Reference Convergence**: Every `\ref`, `\eqref`, `\cref`, `\Cref`, `\autoref`, `\pageref` must match a defined `\label{...}` (`unresolved_refs: []`).
- **Citation Convergence**: Every key in `\cite*` / `\parencite` / `\textcite` must exist in `bib_content` or `\bibitem` (`unresolved_citations: []`).
- **Equation & Table Fidelity**: Every equation (`equations[]`) and table (`tables_and_floats[]`) preserves exact numbers, units, and variable symbols from the source material (`evidence_anchors`).

---

## 3. Root-Cause Error Taxonomy (`error_diagnosis_and_fixes[]` — `编译得通`)

Every diagnosed issue or template adaptation records:
- `fix_id`, `file_or_anchor`, and `error_category`:
  - `unclosed_environment_or_brace`
  - `unescaped_special_character`
  - `undefined_control_sequence_or_missing_package`
  - `package_clash_or_load_order`
  - `math_mode_or_alignment_error`
  - `table_column_or_width_overflow`
  - `undefined_label_or_citation`
  - `template_mandatory_field_missing`
  - `encoding_or_font_engine_mismatch`
  - `missing_file_or_figure_asset`
- `symptom`, `root_cause`, `fix_applied`, `original_snippet`, `repaired_snippet`, and `evidence_anchors`.

---

## 4. Reproducible Build Manifest (`build_manifest` — `复现得了`)

Populated automatically by `validate --auto-repair --out-dir /app/output`:
- `tex_engine`, `recommended_engine`, `engine_version`, `bib_tool`
- `compile_mode` (`compiled_native_tex` | `tex_compile_failed` | `tex_unavailable_preview_only`), `native_compile_succeeded`
- `compile_sequence`, `pass_count`, `documentclass`, `loaded_packages`
- `output_tex_path`, `output_bib_path`, `output_pdf_path`, `pdf_page_count`, `preview_png_paths`
- `log_error_count`, `log_warning_count`, `source_sha256`
