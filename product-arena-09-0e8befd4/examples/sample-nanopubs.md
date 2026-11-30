# Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts

## 1. Publication Info & Validation Summary (`publication_info`)

- **Case ID**: `synthetic-nanopub-example-01`
- **Status**: `success`
- **Source Path**: `C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`
- **Source Format & Page Basis**: `pdf_parsed_json` (`physical_pdf_page_1_based`)
- **Source SHA-256**: `0453f3dbb940964effbcd9052485b7bf5e14a08e2e4476c2b3b0276f0b59a2e4`
- **Validation Summary**: `valid=True`, `nanopublications=7`, `verified_evidence_refs=9`, `errors=0`, `warnings=0`

## 2. Research Focus & Evidence-Backed Answer

- **Focus / Question**: Decompose the key catalytic performance findings, synthesis conditions, pre-reduction prerequisites, and thermal/impurity limitations of dual-site Pt-In/CeO2 into atomic Nanopublications with verbatim evidence anchors.
- **Synthesized Answer**: Dual-site Pt-In/CeO2 (0.25 wt% Pt, 2.0 wt% In on CeO2 nanorods, BET 84 m2/g) achieves 18.4 +/- 0.6% CO2 conversion, 81.2% methanol selectivity, and STY = 0.68 g_MeOH/(g_cat*h) at 260 C and 3.0 MPa [np-01, np-03], outperforming baseline In/CeO2 (9.1% conversion, 64.5% selectivity, STY = 0.27 g_MeOH/(g_cat*h)) [np-04]. This performance requires 300 C H2 pre-reduction for 2 h (omission drops selectivity below 50%) [np-05], degrades by 42% STY above 320 C due to InOx encapsulation [np-06], and was not evaluated for H2S/SO2 flue-gas impurities (>5 ppm S) [np-07].

## 3. Atomic Nanopublications (`nanopublications`)

| ID | State | Subject | Predicate | Object | Polarity | Conditions / Scope | Support Type & Anchors |
|---|---|---|---|---|---|---|---|
| `np-01` | `reported` | Dual-Site Pt-In/CeO2 Catalyst | `synthesized_by` | Sequential wet impregnation on CeO2 nanorods (BET 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt | `positive` | Evaluated across N = 3 independent catalyst batches. | `methodological_premise` (`p0001-b0007` (p.1)) |
| `np-02` | `reported` | Steady-State Fixed-Bed Kinetic Protocol | `operated_at` | 220-300 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h) across N = 3 independent catalyst batches | `positive` | Stainless-steel fixed-bed reactor, N = 3 batches. | `methodological_premise` (`p0001-b0007` (p.1), `p0001-b0008` (p.1)) |
| `np-03` | `reported` | Dual-Site Pt-In/CeO2 Catalyst | `achieves_value` | CO2 conversion 18.4 +/- 0.6%, methanol selectivity 81.2%, and STY 0.68 g_MeOH/(g_cat*h) | `positive` | 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h), N = 3 batches after 300 C H2 pre-reduction for 2 h. | `direct_evidence` (`p0001-b0011` (p.1)) |
| `np-04` | `reported` | Dual-Site Pt-In/CeO2 Catalyst | `outperforms` | Monometallic In/CeO2 Baseline (9.1% CO2 conversion, 64.5% methanol selectivity, STY = 0.27 g_MeOH/(g_cat*h)) | `positive` | Identical reaction conditions at 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h). | `direct_evidence` (`p0001-b0011` (p.1), `p0001-b0012` (p.1)) |
| `np-05` | `reported` | Dual-Site Pt-In/CeO2 Catalyst | `requires_condition` | Pre-reduction at 300 C in pure H2 for 2 h (omitting pre-reduction drops methanol selectivity below 50%) | `positive` | Pre-activation protocol prior to 260 C CO2 hydrogenation. | `methodological_premise` (`p0001-b0015` (p.1)) |
| `np-06` | `reported` | Dual-Site Pt-In/CeO2 Catalyst | `degrades_under` | Thermal excursion above 320 C via InOx migration encapsulating Pt sites (reducing STY by 42%) | `positive` | Stable for 100 h time-on-stream at 260 C; upper thermal stability threshold 320 C. | `boundary_limitation` (`p0002-b0003` (p.2)) |
| `np-07` | `not_reported` | Dual-Site Pt-In/CeO2 Catalyst | `not_evaluated_for` | Tolerance to H2S or SO2 flue-gas sulfur impurities (> 5 ppm S) | `neutral` | Flue-gas impurity poisoning matrix not tested prior to pilot scale-up. | `boundary_limitation` (`p0002-b0003` (p.2)) |

## 4. Detailed Nanopublication Cards (Assertion + Provenance + PublicationInfo)

### [np-01] Dual-site Pt-In/CeO2 catalyst is synthesized by sequential wet impregnation of 2.0 wt% In and 0.25 wt% Pt onto CeO2 nanorods with a BET surface area of 84 m2/g.

- **Assertion Triple**: `(Dual-Site Pt-In/CeO2 Catalyst) --[synthesized_by]--> (Sequential wet impregnation on CeO2 nanorods (BET 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt)` | **State**: `reported` | **Polarity**: `positive`
- **Conditions / Scope**: Evaluated across N = 3 independent catalyst batches.
- **Uncertainty / Boundary**: Laboratory sequential wet impregnation synthesis.
- **Provenance**: `support_type=methodological_premise`, `confidence=high`, `mode=machine_verified_quote` — Explicitly reported in Section 2 Materials and Experimental Methods.
  - **Anchor `p0001-b0007`** (page 1, section `sec-03`): "Catalysts were synthesized by sequential wet impregnation on CeO2 nanorods (BET surface area 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt."
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

### [np-02] Steady-state CO2 hydrogenation kinetic runs operate at 220-300 C, 3.0 MPa total pressure, H2/CO2 molar ratio = 3:1, and GHSV = 24,000 mL/(g*h) across N = 3 batches.

- **Assertion Triple**: `(Steady-State Fixed-Bed Kinetic Protocol) --[operated_at]--> (220-300 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h) across N = 3 independent catalyst batches)` | **State**: `reported` | **Polarity**: `positive`
- **Conditions / Scope**: Stainless-steel fixed-bed reactor, N = 3 batches.
- **Uncertainty / Boundary**: Clean synthetic H2/CO2 feed.
- **Provenance**: `support_type=methodological_premise`, `confidence=high`, `mode=machine_verified_quote` — Directly specifies temperature, pressure, molar ratio, GHSV, and batch denominator N = 3.
  - **Anchor `p0001-b0007`** (page 1, section `sec-03`): "220-300 C, 3.0 MPa total pressure, H2/CO2 molar ratio = 3:1"
  - **Anchor `p0001-b0008`** (page 1, section `sec-03`): "velocity (GHSV) = 24,000 mL/(g*h) across N = 3"
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

### [np-03] Dual-site Pt-In/CeO2 achieves 18.4 +/- 0.6% CO2 conversion, 81.2% methanol selectivity, and a methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h) at 260 C and 3.0 MPa.

- **Assertion Triple**: `(Dual-Site Pt-In/CeO2 Catalyst) --[achieves_value]--> (CO2 conversion 18.4 +/- 0.6%, methanol selectivity 81.2%, and STY 0.68 g_MeOH/(g_cat*h))` | **State**: `reported` | **Polarity**: `positive`
- **Conditions / Scope**: 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h), N = 3 batches after 300 C H2 pre-reduction for 2 h.
- **Uncertainty / Boundary**: Error bar +/- 0.6% across N = 3 batches.
- **Provenance**: `support_type=direct_evidence`, `confidence=high`, `mode=machine_verified_quote` — Exact quantitative conversion, selectivity, and STY reported verbatim in Section 3.
  - **Anchor `p0001-b0011`** (page 1, section `sec-04`): "At 260 C and 3.0 MPa, dual-site Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2%, corresponding to a methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)."
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

### [np-04] Dual-site Pt-In/CeO2 outperforms monometallic baseline In/CeO2, which reaches only 9.1% CO2 conversion, 64.5% methanol selectivity, and STY = 0.27 g_MeOH/(g_cat*h) under identical conditions.

- **Assertion Triple**: `(Dual-Site Pt-In/CeO2 Catalyst) --[outperforms]--> (Monometallic In/CeO2 Baseline (9.1% CO2 conversion, 64.5% methanol selectivity, STY = 0.27 g_MeOH/(g_cat*h)))` | **State**: `reported` | **Polarity**: `positive`
- **Conditions / Scope**: Identical reaction conditions at 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h).
- **Uncertainty / Boundary**: 2.52x improvement in methanol space-time yield.
- **Provenance**: `support_type=direct_evidence`, `confidence=high`, `mode=machine_verified_quote` — Direct baseline comparison under identical conditions reported in the same paragraph.
  - **Anchor `p0001-b0011`** (page 1, section `sec-04`): "Under identical conditions, baseline In/CeO2 reached only 9.1% CO2 conversion and 64.5% methanol"
  - **Anchor `p0001-b0012`** (page 1, section `sec-04`): "selectivity (STY = 0.27 g_MeOH/(g_cat*h))."
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

### [np-05] Achieving high methanol selectivity on Pt-In/CeO2 requires pre-reduction at 300 C in pure H2 for 2 h; omitting pre-reduction drops methanol selectivity below 50%.

- **Assertion Triple**: `(Dual-Site Pt-In/CeO2 Catalyst) --[requires_condition]--> (Pre-reduction at 300 C in pure H2 for 2 h (omitting pre-reduction drops methanol selectivity below 50%))` | **State**: `reported` | **Polarity**: `positive`
- **Conditions / Scope**: Pre-activation protocol prior to 260 C CO2 hydrogenation.
- **Uncertainty / Boundary**: Mandatory activation premise.
- **Provenance**: `support_type=methodological_premise`, `confidence=high`, `mode=machine_verified_quote` — Explicitly states the required pretreatment condition and the quantitative consequence of omitting it.
  - **Anchor `p0001-b0015`** (page 1, section `sec-04`): "These benefits require pre-reduction at 300 C in pure H2 for 2 h; omitting pre-reduction drops methanol selectivity below 50%."
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

### [np-06] Pt-In/CeO2 maintains stable methanol synthesis for 100 h at 260 C but undergoes rapid sintering above 320 C where InOx migration encapsulates Pt sites and reduces STY by 42%.

- **Assertion Triple**: `(Dual-Site Pt-In/CeO2 Catalyst) --[degrades_under]--> (Thermal excursion above 320 C via InOx migration encapsulating Pt sites (reducing STY by 42%))` | **State**: `reported` | **Polarity**: `positive`
- **Conditions / Scope**: Stable for 100 h time-on-stream at 260 C; upper thermal stability threshold 320 C.
- **Uncertainty / Boundary**: Do not operate above 320 C.
- **Provenance**: `support_type=boundary_limitation`, `confidence=high`, `mode=machine_verified_quote` — Directly states both the 100 h stability window at 260 C and the 42% STY degradation mechanism above 320 C.
  - **Anchor `p0002-b0003`** (page 2, section `sec-05`): "Although Pt-In/CeO2 stabilizes methanol synthesis over 100 h time-on-stream at 260 C, rapid sintering occurs above 320 C where InOx migration encapsulates Pt sites and reduces STY by 42%."
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

### [np-07] Tolerance of dual-site Pt-In/CeO2 to H2S or SO2 flue-gas impurities (> 5 ppm S) was not evaluated in this study.

- **Assertion Triple**: `(Dual-Site Pt-In/CeO2 Catalyst) --[not_evaluated_for]--> (Tolerance to H2S or SO2 flue-gas sulfur impurities (> 5 ppm S))` | **State**: `not_reported` | **Polarity**: `neutral`
- **Conditions / Scope**: Flue-gas impurity poisoning matrix not tested prior to pilot scale-up.
- **Uncertainty / Boundary**: Requires dedicated sulfur-poisoning tests before industrial flue-gas deployment.
- **Provenance**: `support_type=boundary_limitation`, `confidence=high`, `mode=machine_verified_quote` — Authors explicitly note in Section 3 and Section 4 that sulfur impurity tolerance was not evaluated.
  - **Anchor `p0002-b0003`** (page 2, section `sec-05`): "Furthermore, tolerance to H2S or SO2 flue-gas impurities was not evaluated in this study and remains an open requirement prior to pilot scale-up."
- **PublicationInfo**: source=`C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_09\fixtures\synthetic_catalysis_paper.pdf`, doi=`None`, year=`None`, sha256=`0453f3dbb940964e...`

## 5. Normalized Entity & Concept Glossary (`entity_glossary`)

| ID | Category | Canonical Name | Aliases | Role / Definition |
|---|---|---|---|---|
| `ent-01` | `material` | **Dual-Site Pt-In/CeO2 Catalyst** | Pt-In/CeO2, 0.25 wt% Pt - 2.0 wt% In/CeO2 | Promoted bimetallic oxide catalyst evaluated for low-temperature CO2 hydrogenation to methanol. |
| `ent-02` | `material` | **Monometallic In/CeO2 Baseline** | In/CeO2, baseline In/CeO2 | Unpromoted reference catalyst compared against Pt-In/CeO2 under identical fixed-bed conditions. |
| `ent-03` | `metric` | **Methanol Space-Time Yield** | STY | Mass of methanol produced per gram of catalyst per hour (g_MeOH/(g_cat*h)). |
| `ent-04` | `reaction` | **Reverse Water-Gas Shift** | RWGS | Competing endothermic side reaction forming CO during CO2 hydrogenation. |
| `ent-05` | `variable` | **Gas Hourly Space Velocity** | GHSV | Volumetric reactant flow rate per unit catalyst mass (fixed at 24,000 mL/(g*h)). |

## 6. Uncertainty, Unreported Parameters & Conflict Log (`uncertainty_and_gaps`)

- **[not_reported]** `flue_gas_sulfur_tolerance`: Tolerance to H2S or SO2 impurities (>5 ppm S) was explicitly not evaluated in Section 3 and Section 4. (Action: Do not extrapolate catalyst lifetime to unpurified industrial flue-gas feeds without sulfur-tolerance experiments.)
