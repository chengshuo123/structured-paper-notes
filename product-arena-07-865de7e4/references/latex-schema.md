# Scientific LaTeX Authoring & Compilation — Field Dictionary, Error Taxonomy & Build Manifest Specification

This reference defines the schema (`latex_source`, `build_manifest`, `element_verification`, `error_diagnosis_and_fixes`) enforced by `latex-writing-compiler` (`scripts/latex_toolkit.py`).

## 1. Compilable LaTeX Source (`latex_source` — `交得可用`)

- `main_tex_filename` & `main_tex_content`: Complete, modular, directly compilable `.tex` file containing `\documentclass`, ordered `\usepackage` declarations (`hyperref` loaded last), `\begin{document}` ... `\end{document}`, and properly escaped special characters (`\%`, `\&`, `\_`).
- `bib_filename` & `bib_content`: Complete BibTeX database covering every key cited via `\cite{...}` in `main_tex_content`.

---

## 2. Static & Dynamic Convergence Verification (`element_verification` — `改得对`)

- **Environment & Brace Balance**: Every `\begin{env}` must match an `\end{env}` in LIFO order, and all non-escaped `{` and `}` must balance.
- **Cross-Reference Convergence**: Every `\ref{label}` and `\eqref{label}` must match a defined `\label{label}` (`unresolved_refs: []`).
- **Citation Convergence**: Every key in `\cite{k1,k2}` must exist in `bib_content` (`@article{k1,...}`) or `\bibitem{k1}` (`unresolved_citations: []`).
- **Equation & Table Fidelity**: Every equation (`equations[]`) and table (`tables_and_floats[]`) preserves exact numbers, units, and variable symbols from the source material (`evidence_anchors`).

---

## 3. Root-Cause Error Taxonomy (`error_diagnosis_and_fixes[]` — `编译得通`)

Every diagnosed issue or template adaptation records:
- `fix_id`, `file_or_anchor`, and `error_category` (`unclosed_environment_or_brace` | `unescaped_special_character` | `undefined_control_sequence_or_missing_package` | `package_clash_or_load_order` | `math_mode_or_alignment_error` | `table_column_or_width_overflow` | `undefined_label_or_citation` | `template_mandatory_field_missing`)
- `symptom`, `root_cause`, `fix_applied`, `original_snippet`, `repaired_snippet`, and `evidence_anchors`.
