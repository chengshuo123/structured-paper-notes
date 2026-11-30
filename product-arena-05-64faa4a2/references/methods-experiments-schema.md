# Methods & Experiments — Field Dictionary, 6-Pillar Coverage & Parameter Provenance Specification

This reference defines the 6-pillar Methods and Experiments schema (`protocol_steps`, `experimental_setup`, `parameter_table`, `datasets_and_splits`, `baseline_controls`, `reproducibility_and_limitations`) enforced by `methods-experiments-writer` (`scripts/write_methods_experiments.py`).

## 1. Six Mandatory Experimental Pillars (`写得全`)

1. **`protocol_steps[]` (方法步骤)**: Each step must specify `input_materials_or_data`, `operation`, `key_parameters`, `output_artifact_or_state`, `decision_or_stopping_criterion`, and verbatim `evidence_anchors`.
2. **`experimental_setup` (实验设置)**: Explicitly separates training/synthesis, validation/pre-activation, and testing/evaluation stages (`hardware_and_instruments`, `software_and_environment`, `random_seeds_and_repeats`, `stage_separation_policy`, `evidence_anchors`).
3. **`parameter_table[]` (参数与来源)**: Records `param_id`, `parameter_name`, `value`, `unit`, `target_component`, `state` (`reported` | `not_reported` | `conflicting`), `source_type` (`config_file` | `experiment_log` | `code_script` | `lab_note` | `requires_author_confirmation`), and `evidence_anchors`.
   - **Prose-to-Table Alignment Rule (`写得准`)**: Every reported numeric value in `parameter_table[]` must match both its cited source anchor AND the prose text in `manuscript_text`.
4. **`datasets_and_splits[]` (数据集与划分)**: Records `name`, `version_or_purity`, `total_size_or_denominator`, `preprocessing_protocol`, `split_ratio_and_randomization`, `subset_roles`, and `evidence_anchors`.
5. **`baseline_controls[]` (对照实验)**: Records `baseline_name`, `version_or_composition`, `budget_and_condition_parity`, `evaluation_metrics`, `statistical_test_and_repeats`, and `evidence_anchors`.
6. **`reproducibility_and_limitations` (可复现性与限制条件)**: Records `reproducibility_checklist` and concrete `operational_limitations` pointing to specific failure regimes (`failure_scenario`, `applicable_scope_boundary`, `evidence_anchors`).
