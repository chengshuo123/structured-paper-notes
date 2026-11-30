---
name: methods-experiments-writer
description: Write reproducible, evidence-anchored Methods and Experiments sections (JSON, Markdown, and CSV) from lab notes, config files (YAML/JSON/TOML), experiment logs, code scripts, JATS XML/JSON, DOCX, or PDFs. Use this Skill whenever a user or evaluation task asks to organize raw experimental records into an executable Methods and Experiments chapter covering protocol steps, experimental setup, parameter provenance tables, datasets and splits, baseline controls, reproducibility checklists, and concrete failure boundaries without fabricating unreported values.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing; optional system Tesseract 5.x for OCR. Multi-file experimental packages (configs, logs, code, JSON, XML, DOCX, Markdown) run on Python standard library alone without external model API keys.
---

# Reproducible Methods & Experiments Section Writer (`methods-experiments-writer` v2.5)

Transform scattered lab notes, configuration files, training/reaction logs, code scripts, and manuscript drafts into **executable, parameter-aligned, and source-verifiable Methods and Experiments chapters** (`manuscript_text` + `protocol_steps` + `experimental_setup` + `parameter_table` + `datasets_and_splits` + `baseline_controls` + `reproducibility_and_limitations` + `author_followup_questions`) across **JSON, Markdown, and CSV**. Never invent missing parameters, random seeds, dataset versions, hardware specs, or repeat counts (`N`) to make a paragraph read smoothly—always mark absent parameters as `state: "not_reported"` and log concrete follow-up questions for the author.

This Skill directly solves the four core requirements and six mandatory elements of **写作09｜方法与实验章节写作：学术写作：完成产物，也保留来源** (`product-arena-05-64faa4a2`):

1. **写得全 (Complete 6-Pillar Coverage)**: Covers all six required experimental dimensions:
   - **方法步骤 (`protocol_steps[]`)**: Ordered, executable step sequence specifying `step_id`, `phase`, `input_materials_or_data`, `operation`, `key_parameters`, `output_artifact_or_state`, `decision_or_stopping_criterion`, and `evidence_anchors`.
   - **实验设置 (`experimental_setup`)**: Separates training/synthesis, validation/characterization, and testing/evaluation regimes (`hardware_and_instruments`, `software_and_environment`, `random_seeds_and_repeats`, `stage_separation_policy`, `evidence_anchors`).
   - **参数与来源 (`parameter_table[]`)**: Structured table recording `param_id`, `parameter_name`, `value`, `unit`, `target_component`, `state` (`reported` | `not_reported` | `conflicting`), `source_type` (`config_file` | `experiment_log` | `code_script` | `lab_note` | `requires_author_confirmation`), and `evidence_anchors`, with deterministic checks ensuring prose values and table values 100% align.
   - **数据集与划分 (`datasets_and_splits[]`)**: Records dataset/sample batch `name`, `version_or_purity`, `total_size_or_denominator`, `preprocessing_protocol`, `split_ratio_and_randomization`, `subset_roles`, and `evidence_anchors`.
   - **对照实验 (`baseline_controls[]`)**: Specifies `baseline_name`, `version_or_composition`, `budget_and_condition_parity` (whether evaluated under identical compute/feed/temperature budget), `evaluation_metrics`, `statistical_test_and_repeats`, and `evidence_anchors`.
   - **可复现性与限制条件 (`reproducibility_and_limitations`)**: Provides a concrete `reproducibility_checklist` (code/protocol version, environment, exact commands/procedures, data/material acquisition) and binds `operational_limitations` to specific physical/algorithmic failure scenarios rather than generic disclaimers.
2. **写得准 (Zero-Fabrication Config/Log/Code-to-Prose Alignment)**: Every parameter value in `parameter_table[]` and `manuscript_text` is cross-checked against the supplied config files, logs, and notes (`scaffold.json`). Conflicts between config files and logs/notes are explicitly flagged (`state: "conflicting"`), never silently overwritten.
3. **做得着 (Executable Reproducibility)**: Steps and parameters retain exact units, temperatures, pressures, learning rates, batch sizes, random seeds, repeat counts (`N`), and stopping criteria so an independent researcher can re-run the experiment.
4. **说得住 (Explicit Gap Audit & Author Follow-Up Checklist)**: Any unreported seed, split ratio, instrument model, or conflicting config parameter is isolated in `author_followup_questions[]` and `uncertainty_and_gaps[]`.

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, inspect `/input/case.json`, `/input/task.md`, and all files under `/input`. Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always invoke helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before parsing experimental files, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/write_methods_experiments.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 2. Parse the Experimental Package & Build the Unified Scaffold (`scaffold.json`)

### Step 2A: If `/input` contains PDF files, parse them first
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/paper.pdf --out /app/work/parsed --ocr auto --time-budget 180
```

### Step 2B: Build the multi-source experimental scaffold (`scaffold.json`)
`write_methods_experiments.py scaffold` accepts a directory (`/input` containing lab notes, `.yaml`/`.json`/`.toml`/`.ini` config files, `.log` files, `.py`/`.sh` scripts, JATS XML/JSON, DOCX, or Markdown) or a single file:

```sh
python /skills/weekly-skill/scripts/write_methods_experiments.py scaffold /input \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` indexes every file (`sources[]`), extracts line/paragraph anchors (`anchors[]`), auto-detects key-value config parameters (`candidate_parameters[]`), and flags any cross-file parameter conflicts (e.g., config file vs. run log).

---

## 3. Read Full Untruncated Experimental Sources & Author the Methods & Experiments Chapter

Export the **100% untruncated text** of all supplied experimental records, configs, logs, and notes into `/app/work/sections_full.md`:

```sh
python /skills/weekly-skill/scripts/write_methods_experiments.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
python /skills/weekly-skill/scripts/write_methods_experiments.py search /app/work/scaffold.json --query "seed" --limit 15
python /skills/weekly-skill/scripts/write_methods_experiments.py anchor /app/work/scaffold.json --id "<anchor_id>" --context 1
```

Following `templates/methods-experiments-template.json` and `references/methods-experiments-schema.md`, author `/app/work/methods_experiments.json` covering all 6 mandatory pillars (`manuscript_text`, `protocol_steps`, `experimental_setup`, `parameter_table`, `datasets_and_splits`, `baseline_controls`, `reproducibility_and_limitations`, `author_followup_questions`, `uncertainty_and_gaps`).

---

## 4. Validate Config-to-Prose Alignment & Compile to Exact `output_contract`

### Step 4A: Run deterministic validation (with `--auto-repair`) and export Markdown + CSVs
```sh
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
- `validate --auto-repair` deterministically verifies all 6 experimental pillars, checks that every reported parameter in `parameter_table[]` matches its verbatim source anchor AND appears consistently in `manuscript_text`, verifies that `not_reported` or `conflicting` parameters are never fabricated, and enriches all locator fields.

### Step 4B: Compile validated Methods & Experiments chapter into `/app/output/result.json`
```sh
python /skills/weekly-skill/scripts/write_methods_experiments.py compile \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/methods_experiments.json \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 5. Minimal Interface Example

A synthetic interface example combining lab notes, a YAML config file, and an execution log (with an intentional config-vs-log discrepancy and an unreported parameter) is provided in `examples/minimal-case.json`, `templates/methods-experiments-template.json`, `examples/sample-output.json`, and `examples/sample-methods-experiments.md`.
