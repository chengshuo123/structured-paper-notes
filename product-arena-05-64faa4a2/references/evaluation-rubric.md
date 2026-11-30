# Methods & Experiments Quality Checklist, 6-Pillar Reproducibility Rubric & Benchmark

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic experimental record fixtures. They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Quality Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can verify any Methods and Experiments deliverable against the four core dimensions of **写作09｜方法与实验章节写作** (`product-arena-05-64faa4a2`):

| Dimension | Check ID | Verification Criterion | Machine Check in `write_methods_experiments.py` | Pass Requirement |
|---|---|---|---|---|
| **写得全** (6-Pillar Completeness) | `ME-CHK-01` | Output covers all 6 required pillars: `protocol_steps`, `experimental_setup`, `parameter_table`, `datasets_and_splits`, `baseline_controls`, and `reproducibility_and_limitations`. | Non-empty structure check on all 6 pillars in `validate_methods_experiments`. | All 6 pillars populated and verified. |
| **写得准** (Config-to-Prose Alignment) | `ME-CHK-02` | Every reported parameter value in `parameter_table[]` matches both its cited source anchor (config/log/code/note) AND the prose text in `manuscript_text`. | Dual numeric check against `cited_texts` and `full_prose`. | `0` fabricated or prose-table mismatched parameter values. |
| **做得着** (Step-by-Step Executability) | `ME-CHK-03` | Every entry in `protocol_steps[]` specifies `input_materials_or_data`, `operation`, `key_parameters`, `output_artifact_or_state`, and `decision_or_stopping_criterion`. | Mandatory field & verbatim anchor check on `protocol_steps[]`. | 100% of steps executable without collapsing multi-step protocols into vague prose. |
| **说得住** (Conflict & Gap Follow-Up) | `ME-CHK-04` | Missing parameters (`state: "not_reported"`) and cross-file discrepancies (`state: "conflicting"`) are explicitly logged in `author_followup_questions[]`, and `operational_limitations` point to concrete failure scenarios. | `detected_parameter_conflicts` & `operational_limitations` check. | `0` guessed defaults or generic boilerplate limitations. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `methods-experiments-writer`

| Failure Mode on Experimental Records | Unassisted Baseline Agent | Agent with `methods-experiments-writer` (`write_methods_experiments.py`) |
|---|---|---|
| **Smooth prose fabrication (`为顺畅补数值`)** | Invents a typical learning rate (`1e-4`), random seed (`42`), or heating ramp rate (`5 C/min`) when the lab notes omit it. | `validate` rejects any reported number not present in the cited source anchor, requiring missing values to be marked `state: "not_reported"` and added to `author_followup_questions[]`. |
| **Silent resolution of config vs. log conflict** | Picks one value when `config.yaml` says `GHSV: 24000` and `run.log` says `GHSV: 18000`, hiding the discrepancy. | `scaffold` auto-detects `detected_parameter_conflicts`, and `parameter_table[]` records `state: "conflicting"` citing both anchors. |
| **Prose-vs-table desynchronization** | Writes `260 C` in the parameter table but `280 C` in the prose paragraph. | `validate` cross-checks every `reported` parameter value against both the source anchor and `manuscript_text`. |
