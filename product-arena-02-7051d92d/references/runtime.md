# Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/polish_manuscript.py`, and `templates/polish-template.json` relative to `SKILL.md`).
- **Input root**: `/input/case.json`, `/input/task.md`, and any manuscript files (`.md`, `.tex`, `.txt`, `.docx`, `.json`, `.xml`, `.pdf`) under `/input`.
- **Workspace**: `/app/work` (`scaffold.json`, `sections_full.md`, `polished.json`).
- **Deliverable root**: `/app/output/result.json` plus companion artifacts (`polished_manuscript.md`, `change_log.csv`, `terminology_glossary.csv`, `validation_report.json`).
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time. Always run `polish_manuscript.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`.

## 2. Adapting to `output_contract` via `init-partial` and `compile`

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/polish_manuscript.py init-partial --case /input/case.json --out /app/output/result.json
   ```
2. **Full Manuscript Reading, Polishing & Validation (`dump-sections` + `validate --auto-repair`)**:
   ```sh
   python /skills/weekly-skill/scripts/polish_manuscript.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   python /skills/weekly-skill/scripts/polish_manuscript.py validate \
     --scaffold /app/work/scaffold.json \
     --polished /app/work/polished.json \
     --case /input/case.json \
     --auto-repair \
     --out-md /app/output/polished_manuscript.md \
     --out-changes-csv /app/output/change_log.csv \
     --out-glossary-csv /app/output/terminology_glossary.csv \
     --report /app/output/validation_report.json
   ```
3. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/polish_manuscript.py compile \
     --scaffold /app/work/scaffold.json \
     --polished /app/work/polished.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```
   `compile` maps the validated layers (`polished_full_text`/`polished_text`/`revised_text`/`manuscript`, `terminology_glossary`/`glossary`/`terminology`, `polished_segments`/`segments`/`paragraphs`, `change_log`/`changes`/`edits`/`sentence_edits`, `quality_audit`, `evidence`/`evidence_anchors`) onto `/input/case.json`'s exact `output_contract`.

## 3. Handling Edge & Failure Modes Honestly

| Scenario | Required Action | Status / State |
|---|---|---|
| Raw draft contains tentative hedges (`may`, `suggests`, `correlates with`) | Preserve the tentative epistemic modality in `polished_text`; never replace with `proves` or `causes`. | `meaning_and_hedge_preserved: true` |
| Raw draft contains colloquialisms or promotional overclaims (`very huge`, `obviously`) | Replace with peer-reviewed academic register (`substantial`, `demonstrates`/`indicates`) and log under `academic_register_tone`. | `status: "success"` |
| Raw draft contains internal numeric discrepancy (e.g., Abstract vs. Table 1) | Conserve the exact numbers in each paragraph's `polished_text` without silently inventing a replacement, and flag the discrepancy in `uncertainty_and_gaps`. | `kind: "internal_draft_discrepancy"` |
| LaTeX commands (`\cite{}`, `\ref{}`, inline `$...$` math) mixed with prose | Protect all LaTeX commands and math environments verbatim while polishing surrounding prose. | `edit_types: ["citation_and_symbol_protection"]` |
