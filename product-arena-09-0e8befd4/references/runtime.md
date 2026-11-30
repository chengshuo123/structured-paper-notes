# Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/nanopub_extract.py`, and `templates/nanopub-template.json` relative to `SKILL.md`).
- **Input root**: `/input/case.json`, `/input/task.md`, and any referenced PDF, JATS XML/JSON, DOCX, or Markdown files under `/input`.
- **Workspace**: `/app/work` for intermediate parsing (`parsed/document.json`, `scaffold.json`, `sections_full.md`, `nanopublications.json`).
- **Deliverable root**: `/app/output/result.json` plus companion artifacts (`nanopublications.md`, `nanopublications.csv`, `validation_report.json`) and any task-requested Office/PDF/PNG files.
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time (16,384 tokens max per response). Always run `nanopub_extract.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`, then replace it atomically via `nanopub_extract.py compile` after validation passes.

## 2. Adapting to `output_contract` via `init-partial` and `compile`

Platform evaluation cases provide an `output_contract` inside `/input/case.json`. Because contracts vary across cases (some specify a strict JSON Schema with `additionalProperties: false` and custom field names like `nanopublications`, `assertions`, `claims`, `provenance`, `evidence`, or `answer`, while others specify a required-field list), use the built-in compiler:

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/nanopub_extract.py init-partial --case /input/case.json --out /app/output/result.json
   ```
   Reads `/input/case.json`, preserves `case_id` verbatim, and populates every required contract key with type-valid initial `partial` values.

2. **Full Section Reading, Atomic Authoring & Validation (`dump-sections` + `validate --auto-repair`)**:
   ```sh
   python /skills/weekly-skill/scripts/nanopub_extract.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   python /skills/weekly-skill/scripts/nanopub_extract.py validate \
     --scaffold /app/work/scaffold.json \
     --nanopubs /app/work/nanopublications.json \
     --case /input/case.json \
     --auto-repair \
     --out-md /app/output/nanopublications.md \
     --out-csv /app/output/nanopublications.csv \
     --report /app/output/validation_report.json
   ```
   Read `/app/work/sections_full.md` to inspect 100% untruncated section anchors in original order, author `/app/work/nanopublications.json` using the canonical Nanopublication structure (`nanopublications[]` with `assertion`, `provenance`, `publication_info`, plus `entity_glossary` and `uncertainty_and_gaps`), and run `validate --auto-repair` to align any off-by-one `anchor_id`s, expand ellipsis quotes into continuous verbatim substrings, normalize controlled predicates, enrich all locator fields, and emit `/app/output/nanopublications.md` and `/app/output/nanopublications.csv`.

3. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/nanopub_extract.py compile \
     --scaffold /app/work/scaffold.json \
     --nanopubs /app/work/nanopublications.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```
   `compile` maps the canonical Nanopublication layers onto any contract-specific property names (`nanopublications`/`nanopubs`/`knowledge_units`, `assertions`/`claims`/`triples`, `provenance`/`evidence_anchors`/`evidence`/`sources`, `publication_info`/`paper_metadata`, `direct_answer`/`answer`/`summary`), strips unallowed extra keys when `additionalProperties: false` is set, ensures companion `nanopublications.md` and `nanopublications.csv` exist in `/app/output/`, and runs an immediate contract schema check on the written `/app/output/result.json`.

## 3. Handling Edge & Failure Modes Honestly

| Scenario | Required Action | Status / Assertion State |
|---|---|---|
| Two-column PDF with spanning titles/tables | Run `parse_pdf.py`; verify reading order and `continuation_of` table links in `scaffold.json`. | `status: "success"` |
| JATS XML (`.xml`), publisher JSON (`.json`), or `.docx` without PDF page numbers | Run `nanopub_extract.py scaffold` directly on the file; keep `page: null` and cite `anchor_id` (`paragraph_id`). Never invent `page: 1`. | `status: "success"` |
| Scanned PDF with no native text layer | Run `parse_pdf.py --ocr auto`; if Tesseract or language data is unavailable, render key pages (`--render-pages`) and record visual reading boundaries. | `status: "partial"`, assertion `state: "unreadable"` for unrecovered regions |
| Encrypted PDF without password or corrupted file | Capture the structured error from `parse_pdf.py` (exit code `1`); do not guess paper contents from the filename. | `status: "unreadable"` or `"error"` |
| Parameter, sample size (`N`), or condition not mentioned in the paper | Search `scaffold.json` across relevant sections; emit a Nanopublication with `predicate: "not_evaluated_for"` and `state: "not_reported"` (or record in `uncertainty_and_gaps`). | Assertion `state: "not_reported"` |
| Discrepancy between text and table/figure | Cite both anchors (e.g., paragraph block and table block) in `provenance.evidence_anchors` and set `state: "conflicting"` without fabricating a reconciliation. | Assertion `state: "conflicting"` |
