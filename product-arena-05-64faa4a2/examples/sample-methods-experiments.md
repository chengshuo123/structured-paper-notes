# Reproducible Methods & Experiments Chapter + Parameter Provenance Report

## 1. Validation & 6-Pillar Completeness Summary

- **Case ID**: `synthetic-methods-exp-example-01` | **Status**: `success`
- **Validation Summary**: `valid=True`, `protocol_steps=4`, `parameters=6`, `datasets=1`, `baselines=1`, `verified_evidence_refs=17`

## 2. Complete Methods & Experiments Chapter (`manuscript_text`)

### 2. Materials and Catalyst Preparation Methods

**Step 1 (Support Preprocessing)**: Commercial CeO2 nanorods (Sigma-Aldrich, 99.95% trace metals basis, BET surface area 84 m2/g) were dried at 120 C for 12 h and sieved to a uniform particle size fraction of 40-60 mesh (250-425 um).

**Step 2 (First-Stage Indium Impregnation & Calcination)**: Dual-site Pt-In/CeO2 catalysts were prepared via sequential wet impregnation. The sieved CeO2 nanorods were impregnated with an aqueous In(NO3)3 precursor solution to achieve a nominal loading of 2.0 wt% In, dried at 110 C for 6 h, and calcined in static air at 450 C for 4 h (note: the heating ramp rate was not reported in the laboratory notebook and requires author confirmation).

**Step 3 (Second-Stage Platinum Promotion)**: The calcined In/CeO2 intermediate was subsequently impregnated with aqueous H2PtCl6 to achieve 0.25 wt% Pt loading, followed by drying at 110 C for 6 h. Monometallic baseline In/CeO2 (2.0 wt% In on identical 40-60 mesh CeO2 nanorods) was prepared under the exact same drying (110 C, 6 h) and calcination (450 C, 4 h) budget without Pt addition.

### 3. Experimental Setup, Evaluation Protocol, and Reproducibility Boundaries

**3.1 Reactor Hardware, Online Analytics, and Stage Separation**: Catalytic evaluations were performed in an automated fixed-bed microreactor (`PidEngTech-Microactivity-Effi-v2.4`) coupled to an online gas chromatograph (`Agilent-8890-TCD-FID`). To prevent condition cross-contamination, catalyst synthesis/calcination, in situ H2 pre-reduction activation, and steady-state kinetic testing were strictly separated.

**3.2 In Situ Pre-Reduction and Steady-State Kinetic Conditions**: For each run, 0.50 g of sieved catalyst (40-60 mesh) was loaded into the reactor. Note on N2 purge flow discrepancy: `reactor_config.yaml` specifies `n2_purge_flow_mL_min = 40` mL/min whereas `run_log.txt` records `50` mL/min (flagged as `conflicting` for author verification). Prior to reaction, the catalyst bed was pre-reduced in situ at 300 C in pure H2 (50 mL/min) for 2.0 h. Following cooling to the reaction temperature of 260 C, the reactor was pressurized to 3.0 MPa under a reactant feed with an H2/CO2 molar ratio of 3.0 and a gas hourly space velocity (GHSV) of 24000 mL/(g*h).

**3.3 Batch Allocation, Baseline Parity, and Statistical Protocol**: Evaluations were replicated across N = 3 independent catalyst batches (Batch-A, Batch-B, Batch-C; allocated as 2 synthesis calibration batches and 1 blind holdout verification batch under sampling seed `202605`). Under identical operating conditions (260 C, 3.0 MPa, GHSV = 24000 mL/(g*h)), dual-site Pt-In/CeO2 achieved 18.4 +/- 0.6% CO2 conversion, 81.2% methanol selectivity, and STY = 0.68 g_MeOH/(g_cat*h), compared against monometallic baseline In/CeO2 (9.1% conversion, 64.5% selectivity, STY = 0.27 g_MeOH/(g_cat*h); two-sided Welch t-test p = 0.0018).

**3.4 Operational Failure Scenarios and Limitations**: Omitting the 300 C H2 pre-reduction step causes methanol selectivity to drop below 50%. Operating above 320 C induces rapid thermal sintering and InOx encapsulation of Pt sites, reducing STY by 42%.

## 3. Ordered Executable Protocol Steps (`protocol_steps` — 方法步骤)

| Step ID | Phase | Input Materials / Data | Operation | Key Parameters | Output State | Stopping / Judgment Criterion |
|---|---|---|---|---|---|---|
| `step-01` | `preparation` | Commercial CeO2 nanorods (Sigma-Aldrich, 99.95% purity, BET 84 m2/g) | Thermal drying at 120 C for 12 h followed by mechanical sieving | 120 C, 12 h, 40-60 mesh (250-425 um) | Moisture-free 40-60 mesh CeO2 nanorod support | Particle size strictly within 250-425 um sieve fraction after 12 h drying |
| `step-02` | `synthesis_or_training` | 40-60 mesh CeO2 nanorods + aqueous In(NO3)3 precursor + aqueous H2PtCl6 precursor | Sequential wet impregnation of 2.0 wt% In (dried 110 C for 6 h, calcined 450 C for 4 h) followed by 0.25 wt% Pt impregnation and drying at 110 C for 6 h | 2.0 wt% In, 0.25 wt% Pt, drying 110 C (6 h), calcination 450 C (4 h; ramp rate not_reported) | Calcined dual-site Pt-In/CeO2 catalyst precursor (N = 3 independent batches) | Completion of 4 h calcination at 450 C and 6 h second-stage drying at 110 C |
| `step-03` | `activation_or_validation` | 0.50 g catalyst bed loaded in PidEngTech-Microactivity-Effi-v2.4 fixed-bed reactor | In situ reductive activation under pure H2 flow prior to CO2 hydrogenation | 0.50 g catalyst, 300 C, pure H2 (50 mL/min), 2.0 h | Activated dual-site Pt-In/CeO2 catalyst bed ready for reactant feed | 2.0 h hold at 300 C under 50 mL/min pure H2 followed by cooling to 260 C |
| `step-04` | `evaluation_or_testing` | Activated 0.50 g catalyst bed + H2/CO2 reactant feed (molar ratio 3.0) | Steady-state fixed-bed CO2 hydrogenation with online Agilent-8890-TCD-FID GC quantification across N = 3 batches | 260 C, 3.0 MPa, H2/CO2 = 3.0, GHSV = 24000 mL/(g*h), N = 3 batches | Steady-state CO2 conversion (18.4 +/- 0.6%), methanol selectivity (81.2%), and STY (0.68 g_MeOH/(g_cat*h)) | Steady-state GC sampling across N = 3 independent batches (Welch t-test p = 0.0018 vs. baseline) |

## 4. Parameter Provenance & Config-to-Prose Alignment Table (`parameter_table` — 参数与来源)

| Param ID | Parameter Name | Value | Unit | Target Component | State | Source Type | Source Anchors |
|---|---|---|---|---|---|---|---|
| `param-01` | **reaction_temperature_C** | `260` | `C` | Fixed-bed steady-state CO2 hydrogenation | `reported` | `config_file` | `src-02-p0001` |
| `param-02` | **total_pressure_MPa** | `3.0` | `MPa` | Fixed-bed steady-state CO2 hydrogenation | `reported` | `config_file` | `src-02-p0001` |
| `param-03` | **ghsv_mL_g_h** | `24000` | `mL/(g*h)` | Reactant gas hourly space velocity | `reported` | `config_file` | `src-02-p0001` |
| `param-04` | **catalyst_mass_g** | `0.50` | `g` | Fixed-bed catalyst loading | `reported` | `config_file` | `src-02-p0001` |
| `param-05` | **n2_purge_flow_mL_min** | `40 (reactor_config.yaml) vs. 50 (run_log.txt)` | `mL/min` | Pre-reaction N2 inert purge flow | `conflicting` | `requires_author_confirmation` | `src-02-p0001`, `src-03-p0001` |
| `param-06` | **calcination_heating_ramp_rate** | `not_reported` | `C/min` | 450 C air calcination step | `not_reported` | `requires_author_confirmation` | `src-01-p0002` |

## 5. Datasets, Sample Batches & Splits (`datasets_and_splits`) and Baseline Controls (`baseline_controls`)

- **Dataset / Batch `CeO2-Supported Pt-In Catalyst Batch Series (Batch-A, Batch-B, Batch-C)`** (Version/Purity: `Sigma-Aldrich CeO2 nanorods (99.95% trace metals basis, BET 84 m2/g)`, Size/Denominator: `N = 3 independent synthesis batches (0.50 g per reactor loading)`): Preprocessing=Dried at 120 C for 12 h and sieved to 40-60 mesh (250-425 um). | Splits=2 synthesis calibration batches + 1 blind holdout verification batch (sampling seed 202605).
- **Baseline `Monometallic In/CeO2 Reference Catalyst`** (`2.0 wt% In on identical 40-60 mesh CeO2 nanorods (BET 84 m2/g), 0 wt% Pt`): Parity=Evaluated under identical drying (110 C, 6 h), calcination (450 C, 4 h), H2 pre-reduction (300 C, 2 h), and reaction conditions (260 C, 3.0 MPa, GHSV = 24000 mL/(g*h), 0.50 g bed). | Metrics=CO2 conversion (%), methanol selectivity (%), and methanol space-time yield STY (g_MeOH/(g_cat*h)). | Stats/Repeats=Mean +/- SD across N = 3 independent batches; two-sided Welch t-test (p = 0.0018).

## 6. Author Follow-Up Questions & Unreported/Conflicting Items (`author_followup_questions` & `uncertainty_and_gaps`)

- **`ask-01`** (`calcination_heating_ramp_rate`, `not_reported`): What heating ramp rate (in C/min) was used to reach the 450 C calcination plateau during Step 2? (Impact: Heating ramp rate controls CeO2 oxygen vacancy density and InOx dispersion.)
- **`ask-02`** (`n2_purge_flow_mL_min`, `config_vs_log_conflict`): reactor_config.yaml specifies n2_purge_flow_mL_min = 40 mL/min, whereas run_log.txt records 50 mL/min. Which flow rate was actually executed? (Impact: Ensures exact pre-activation purge protocol alignment between config and runtime logs.)
