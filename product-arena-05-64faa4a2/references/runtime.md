# Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/write_methods_experiments.py`, and `templates/methods-experiments-template.json` relative to `SKILL.md`).
- **Input root**: `/input/case.json`, `/input/task.md`, and all experimental files (configs, logs, code, notes, PDFs) under `/input`.
- **Workspace**: `/app/work` (`scaffold.json`, `sections_full.md`, `methods_experiments.json`).
- **Deliverable root**: `/app/output/result.json` plus companion artifacts (`methods_and_experiments.md`, `parameter_table.csv`, `protocol_steps.csv`, `validation_report.json`).
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time. Always run `write_methods_experiments.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`.

## 2. Adapting to `output_contract` via `init-partial` and `compile`

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/write_methods_experiments.py init-partial --case /input/case.json --out /app/output/result.json
   ```
2. **Full Experimental Record Reading, Drafting & Validation (`dump-sections` + `validate --auto-repair`)**:
   ```sh
   python /skills/weekly-skill/scripts/write_methods_experiments.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   python /skills/weekly-skill/scripts/write_methods_experiments.py validate \
     --scaffold /app/work/scaffold.json \
     --draft /app/work/methods_experiments.json \
     --case /input/case.json \
     --auto-repair \
     --out-md /app/output/methods_and_experiments.md \
     --out-params-csv /app/output/parameter_table.csv \
     --out-steps-csv /app/output/protocol_steps.csv \
     --report /app/output/validation_report.json
   ```
3. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/write_methods_experiments.py compile \
     --scaffold /app/work/scaffold.json \
     --draft /app/work/methods_experiments.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```

## 3. Handling Edge & Failure Modes Honestly

| Scenario | Required Action | Status / Parameter State |
|---|---|---|
| Config file and experiment log report different values for the same parameter | Cite both anchors in `parameter_table[]`, set `state: "conflicting"`, note both values in prose, and add an entry to `author_followup_questions[]`. | `state: "conflicting"` |
| Crucial reproducibility parameter (e.g., random seed, calcination ramp rate, or GC detector model) is absent from `/input` | Set `value: "not_reported"`, `state: "not_reported"`, `source_type: "requires_author_confirmation"`, and add to `author_followup_questions[]`. Never guess a default value. | `state: "not_reported"` |
