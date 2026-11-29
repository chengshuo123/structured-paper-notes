# Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts

## 1. Provenance & Run Status

- **Case ID**: `synthetic-notes-example-01`
- **Status**: `success`
- **Source Path**: `C:\Users\sure1\AppData\Roaming\CherryStudio\Data\Agents\system\2026-11-28\3b183e36-04b4-47c6-a8bb-e95532511957\tests_work\fixtures\synthetic_catalysis_paper.pdf`
- **Source Format & Page Basis**: `pdf_parsed_json` (`physical_pdf_page_1_based`)
- **Source SHA-256**: `e6ece838d7ef4b3d255fe2f3ce7b61c75dda9022a063749a9f8da4d3b82d619c`
- **Validation Summary**: `valid=True`, `verified_evidence_refs=14`, `errors=0`, `warnings=1`

## 2. Standardized Paper Card (`paper_card`)

| Field | State | Summary & Premise Conditions | Source Anchors |
|---|---|---|---|
| `research_question` | `reported` | Evaluate whether atomic Pt promotion on In/CeO2 lowers the H2 activation barrier for CO2-to-methanol hydrogenation below 300 C without accelerating RWGS. *(Premise/Scope: Fixed-bed CO2 hydrogenation at 220-300 C, 3.0 MPa.)* | `p0001-b0005` (p.1) |
| `data_and_materials` | `reported` | CeO2 nanorod support (BET surface area 84 m2/g) loaded with 2.0 wt% In and 0.25 wt% Pt across N = 3 independent catalyst batches. *(Premise/Scope: Sequential wet impregnation synthesis, N = 3 batches.)* | `p0001-b0007` (p.1) |
| `methodology_and_conditions` | `reported` | Steady-state kinetic evaluation in a stainless-steel fixed-bed reactor comparing dual-site Pt-In/CeO2 against monometallic In/CeO2. *(Premise/Scope: 220-300 C, 3.0 MPa, H2/CO2 molar ratio = 3:1, GHSV = 24,000 mL/(g*h).)* | `p0001-b0007` (p.1), `p0001-b0008` (p.1) |
| `key_findings` | `reported` | Dual-site Pt-In/CeO2 reaches 18.4 +/- 0.6% CO2 conversion, 81.2% methanol selectivity, and STY = 0.68 g_MeOH/(g_cat*h) at 260 C, outperforming baseline In/CeO2 (9.1% conversion, 64.5% selectivity, STY = 0.27 g_MeOH/(g_cat*h)). *(Premise/Scope: 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h).)* | `p0001-b0011` (p.1) |
| `premises_and_assumptions` | `reported` | Catalyst must undergo pre-reduction at 300 C in pure H2 for 2 h prior to reaction; omitting pre-reduction causes methanol selectivity to fall below 50%. *(Premise/Scope: Pre-reduction at 300 C in pure H2 for 2 h; clean feed without sulfur impurities.)* | `p0001-b0015` (p.1) |
| `limitations_and_scope` | `reported` | Rapid sintering occurs above 320 C due to InOx migration encapsulating Pt sites (reducing STY by 42%), and tolerance to H2S/SO2 flue-gas impurities was not evaluated. *(Premise/Scope: Upper thermal stability bound 320 C; sulfur impurity tolerance untested.)* | `p0002-b0003` (p.2) |

## 3. Section-Aligned Notes (`section_notes`)

### [sec-02] 1. Introduction

- **Section Role / Transition**: Defines the low-temperature conversion bottleneck and formulates the dual-site Pt-In hypothesis.
- **Purpose**: Motivate atomic Pt promotion on In/CeO2 to suppress RWGS while activating H2.
- **Methods & Conditions**: Literature gap analysis below 300 C.
- **Key Findings**: Identifies the trade-off between H2 activation and CO selectivity.
- **Limitations / Boundaries**: Requires experimental verification across controlled batches.
- **Evidence Anchors**:
  - `p0001-b0005`, page 1: "conventional oxide catalysts suffer from low conversion below 300 C"

### [sec-03] 2. Materials and Experimental Methods

- **Section Role / Transition**: Specifies the synthesis and reactor protocol used to test the Section 1 hypothesis.
- **Purpose**: Establish reproducible catalyst composition and kinetic test parameters.
- **Methods & Conditions**: 2.0 wt% In, 0.25 wt% Pt on CeO2 nanorods (84 m2/g); 220-300 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h), N = 3 batches.
- **Key Findings**: Provides controlled baseline against monometallic In/CeO2.
- **Limitations / Boundaries**: Feed impurity S > 5 ppm was not included in the test matrix.
- **Evidence Anchors**:
  - `p0001-b0007`, page 1: "2.0 wt% In and 0.25 wt% Pt"

### [sec-04] 3. Results and Discussion

- **Section Role / Transition**: Quantifies the conversion and selectivity gain of Pt-In/CeO2 over In/CeO2 and identifies the pre-reduction prerequisite.
- **Purpose**: Compare steady-state conversion, selectivity, and STY at 260 C and 3.0 MPa.
- **Methods & Conditions**: 260 C, 3.0 MPa after 300 C H2 pre-reduction for 2 h.
- **Key Findings**: 18.4 +/- 0.6% conversion, 81.2% MeOH selectivity, STY = 0.68 vs. 0.27 g_MeOH/(g_cat*h).
- **Limitations / Boundaries**: Omitting pre-reduction drops methanol selectivity below 50%.
- **Evidence Anchors**:
  - `p0001-b0011`, page 1: "methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)"

### [sec-05] 4. Limitations and Conclusions

- **Section Role / Transition**: Bounds the operational envelope (<=320 C) and identifies untested flue-gas impurity tolerance.
- **Purpose**: Summarize 100 h stability and high-temperature deactivation mechanism.
- **Methods & Conditions**: 100 h time-on-stream at 260 C and thermal excursion above 320 C.
- **Key Findings**: Stable for 100 h at 260 C, but loses 42% STY above 320 C due to InOx encapsulation.
- **Limitations / Boundaries**: H2S and SO2 impurity tolerance was not evaluated.
- **Evidence Anchors**:
  - `p0002-b0003`, page 2: "tolerance to H2S or SO2 flue-gas impurities was not evaluated in this study"

## 4. Retrievable Knowledge Points (`knowledge_points`)

| ID | Category | Canonical Term & Aliases | Definition / Claim & Premise | Verification | Anchors |
|---|---|---|---|---|---|
| `kp-01` | `concept` | **Reverse Water-Gas Shift** (RWGS) | Competing side reaction producing CO that is suppressed by dual-site Pt-In/CeO2 relative to monometallic In/CeO2. *[Scope: CO2 hydrogenation at 220-300 C, 3.0 MPa]* | `machine_verified_quote` | `p0001-b0005` |
| `kp-02` | `variable` | **Gas Hourly Space Velocity** (GHSV) | Fixed at 24,000 mL/(g*h) across all steady-state kinetic evaluations. *[Scope: Stainless-steel fixed-bed reactor, H2/CO2 = 3:1]* | `machine_verified_quote` | `p0001-b0008` |
| `kp-03` | `finding` | **Space-Time Yield** (STY) | Reached 0.68 g_MeOH/(g_cat*h) on Pt-In/CeO2 versus 0.27 g_MeOH/(g_cat*h) on baseline In/CeO2 (2.52x improvement). *[Scope: 260 C, 3.0 MPa, after 300 C H2 pre-reduction for 2 h]* | `machine_verified_quote` | `p0001-b0011` |

## 5. Uncertainty, Gaps & Human Verification Boundary

- **[not_reported]** `flue_gas_sulfur_tolerance`: Tolerance to H2S or SO2 impurities (>5 ppm) was explicitly not evaluated. (Action: Do not extrapolate catalyst lifetime to raw unpurified flue-gas feeds without sulfur-poisoning tests.)
