# Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/write_intro_related.py`, and `templates/intro-related-template.json` relative to `SKILL.md`).
- **Input root**: `/input/case.json`, `/input/task.md`, and all literature/manuscript files under `/input`.
- **Workspace**: `/app/work` (`scaffold.json`, `sections_full.md`, `intro_related.json`).
- **Deliverable root**: `/app/output/result.json` plus companion artifacts (`introduction_and_related_work.md`, `citation_coverage.csv`, `related_work_taxonomy.csv`, `validation_report.json`).
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time. Always run `write_intro_related.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`.

## 2. Adapting to `output_contract` via `init-partial` and `compile`

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/write_intro_related.py init-partial --case /input/case.json --out /app/output/result.json
   ```
2. **Full Literature Reading, Drafting & Validation (`dump-sections` + `validate --auto-repair`)**:
   ```sh
   python /skills/weekly-skill/scripts/write_intro_related.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   python /skills/weekly-skill/scripts/write_intro_related.py validate \
     --scaffold /app/work/scaffold.json \
     --draft /app/work/intro_related.json \
     --case /input/case.json \
     --auto-repair \
     --out-md /app/output/introduction_and_related_work.md \
     --out-citations-csv /app/output/citation_coverage.csv \
     --out-taxonomy-csv /app/output/related_work_taxonomy.csv \
     --report /app/output/validation_report.json
   ```
3. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/write_intro_related.py compile \
     --scaffold /app/work/scaffold.json \
     --draft /app/work/intro_related.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```
   `compile` maps the validated layers (`manuscript_text`/`introduction`/`related_work`/`full_text`, `research_background`/`background`, `related_work_taxonomy`/`taxonomy`, `research_gaps`/`gaps`, `contributions`, `citation_registry`/`citations`/`references`, `evidence`/`evidence_anchors`) onto `/input/case.json`'s exact `output_contract`.

## 3. Handling Edge & Failure Modes Honestly

| Scenario | Required Action | Status / State |
|---|---|---|
| Input literature package lacks a full bibliography for a mentioned subtopic | Cite only the references actually present in `/input`, and log the missing subtopic coverage in `uncertainty_and_gaps` (`kind: "missing_material"`). Never invent a fake citation. | `status: "success"` or `"partial"` |
| Two cited papers report conflicting findings | Cite both `ref_id`s in `related_work_taxonomy` and `research_gaps` with `claim_type: "conflicting_literature_evidence"`, using their conflict as an explicit research gap motivation. | `claim_type: "conflicting_literature_evidence"` |
| Current paper's experimental summary omits a baseline or condition | Bound `contributions[].scope_and_non_overclaim_boundary` strictly to the reported results and log the untested condition in `uncertainty_and_gaps` (`kind: "not_reported"`). | `kind: "not_reported"` |
