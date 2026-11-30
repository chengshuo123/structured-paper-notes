# Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/translate_paper.py`, and `templates/translation-template.json` relative to `SKILL.md`).
- **Input root**: `/input/case.json`, `/input/task.md`, and any referenced PDF, JATS XML/JSON, DOCX, or Markdown files under `/input`.
- **Workspace**: `/app/work` (`parsed/document.json`, `scaffold.json`, `sections_full.md`, `translation.json`).
- **Deliverable root**: `/app/output/result.json` plus companion artifacts (`bilingual_translation.md`, `glossary.csv`, `bilingual_segments.csv`, `validation_report.json`).
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time. Always run `translate_paper.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`.

## 2. Adapting to `output_contract` via `init-partial` and `compile`

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/translate_paper.py init-partial --case /input/case.json --out /app/output/result.json
   ```
2. **Full Section Reading, Terminology Locking & Validation (`dump-sections` + `validate --auto-repair`)**:
   ```sh
   python /skills/weekly-skill/scripts/translate_paper.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   python /skills/weekly-skill/scripts/translate_paper.py validate \
     --scaffold /app/work/scaffold.json \
     --translation /app/work/translation.json \
     --case /input/case.json \
     --auto-repair \
     --out-md /app/output/bilingual_translation.md \
     --out-glossary-csv /app/output/glossary.csv \
     --out-segments-csv /app/output/bilingual_segments.csv \
     --report /app/output/validation_report.json
   ```
3. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/translate_paper.py compile \
     --scaffold /app/work/scaffold.json \
     --translation /app/work/translation.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```
   `compile` maps the validated bilingual layers (`glossary`/`terminology`/`terms`, `bilingual_segments`/`segments`/`paragraphs`/`translations`, `translation`/`translated_text`/`direct_answer`/`answer`, `quality_audit`/`verification_report`, `evidence`/`evidence_anchors`/`provenance`) onto `/input/case.json`'s exact `output_contract`.

## 3. Handling Edge & Failure Modes Honestly

| Scenario | Required Action | Status / Segment State |
|---|---|---|
| Two-column PDF with cross-column or cross-page paragraphs/tables | Run `parse_pdf.py`; preserve reading order and `continuation_of` links in `scaffold.json`. | `status: "success"` |
| JATS XML/JSON or DOCX without physical PDF page numbers | Keep `page: null` in all `bilingual_segments` and `evidence_anchors`. Never invent `page: 1`. | `page_basis: "unpaginated"` |
| Image-only formula or blurred scanned text | Render page via `parse_pdf.py --render-pages`, transcribe recoverable symbols, and mark `verification_mode: "requires_human_confirmation"` in segment and `uncertainty_and_gaps`. | `state: "partially_translated"` or `"unreadable"` |
| Source text contains an internal numeric discrepancy (e.g., text vs. table) | Translate both faithfully without silently altering the author's numbers, and log the discrepancy in `uncertainty_and_gaps` (`kind: "source_typo_preserved"`). | `status: "success"` |
