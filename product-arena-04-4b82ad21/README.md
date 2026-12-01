# Introduction and Related Work Writer — v3.0

A reusable Skill for 写作08｜引言与相关工作写作 (`product-arena-04-4b82ad21`). It turns supplied literature and current-study records into editable Introduction/Related Work prose, a comparative literature map, scoped gap reasoning, bounded contributions and a claim-level citation audit.

Public source: https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-04-4b82ad21

## Install and invoke

Use Python 3.10+ and install `requirements.txt` in the local runtime: PyMuPDF >=1.24,<1.27 and jsonschema >=4,<5. OCR is optional and needs the runtime's Tesseract/language packs. No model API key or external retrieval endpoint is used by these scripts. Load `SKILL.md` in an Agent and ask it to write or revise an introduction/related-work section from actual supplied materials.

```sh
python scripts/write_intro_related.py init-partial --case /input/case.json --out /app/output/result.json
python scripts/write_intro_related.py scaffold /input --case-id ACTUAL_CASE_ID --out /app/work/scaffold.json
python scripts/write_intro_related.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
# Agent reads the full pack and writes /app/work/intro_related.json from actual evidence.
python scripts/write_intro_related.py finish --scaffold /app/work/scaffold.json --draft /app/work/intro_related.json --case /input/case.json --auto-repair --out /app/output/result.json
```

A complete synthetic interface packet is in `examples/`; it is not an official case. The external regression script demonstrates a reproducible call without a model, using a labeled synthetic draft. The manuscript itself is authored by the Agent at runtime.

## Methods

1. Recursively index actual PDF/JATS XML/JSON/DOCX/Markdown/text/LaTeX material and BibTeX/RIS metadata. Namespace all anchors so equal paragraph IDs in different papers cannot collide. Distinguish source text from candidate citation metadata. Do not invent missing metadata from a filename or task label.
2. Read the full untruncated evidence pack. Build a literature matrix and classify prior work versus current-study methods/results.
3. Compare works on explicit scientific axes, preserve conditions, reason from documented premises to bounded gaps, and map contributions to actual current-study evidence.
4. Save cohesive prose before elaborating the audit. Review factual clauses separately against their source quotes and keep each citation beside the supported claim.
5. Check exact quotes/locators, reference identity and ownership, local numeric tokens, gap/contribution links and the real output contract. Unknown required fields fail visibly; direct `contract_result` supports case-specific nested structures.

`finish` emits `result.json`, `manuscript.md`, `writing_audit.json/.md`, `claim_evidence.csv`, `citation_coverage.csv`, `related_work_taxonomy.csv` and `validation_report.json`. If validation fails, it saves `result_candidate.json` while retaining the last result checkpoint. The audit reports its scientific verification limits.

## Files

- `SKILL.md`: actual runtime instructions, failure handling and budget.
- `scripts/write_intro_related.py`: workflow CLI, exact provenance and writing-audit checks.
- `scripts/source_index.py`: multi-format/source index and complete reading pack.
- `scripts/contract_io.py`: conservative schema projection and validation.
- `scripts/parse_pdf.py`: reused column-aware parser from the supplied reference package; physical page/bbox and table extraction.
- `references/writing-playbook.md`: paragraph design, fair comparison, gap inference, contribution and editorial review.
- `references/intro-related-schema.md`: working audit interface.
- `references/runtime.md`: real-case contract and recovery.
- `references/evaluation-rubric.md`: 12 review criteria, local tests and explicit limits.
- `templates/intro-related-template.json`: empty reusable working structure.
- `examples/`: explicitly synthetic input, contract, invocation and illustrative manuscript/audit.

## Compatibility and limitations

Chinese and English prose, numeric or author-year citations, scientific disciplines with supplied evidence. The helpers check provenance and structure, not scientific novelty, causal interpretation, metric comparability or stylistic quality. LaTeX is indexed as text, not semantically compiled; Office/LaTeX exports and actual previews use external runtime tools only if requested. Complex scans, malformed files, unmatched bibliographies and missing study records require honest partial results. A metadata-only bibliography cannot justify a scientific claim.

This revision repairs v2.5's disconnected PDF indexing, source-ID collisions, weak citation identity checks and empty-field contract coercion. No official score or baseline gain is claimed for v3.0 before platform evaluation. Tests and evaluation reports live outside the submitted Skill; only reusable code and labeled interface examples are bundled.

## Maintenance

Version 3.0. Preserve original evidence when upgrading a parser. Add regression cases for new formats and contract variants. Recheck schema projection and source ownership after every change. The public repository records revision history; this package introduces no additional license grant for third-party scientific materials.
