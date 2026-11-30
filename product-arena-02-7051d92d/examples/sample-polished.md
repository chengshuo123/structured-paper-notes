# 1. Abstract

## 1. Source Metadata & Quality Audit (`quality_audit`)

- **Case ID**: `synthetic-polish-example-01` | **Status**: `success`
- **Source Path**: `raw_manuscript.md` (`md`, `unpaginated`)
- **Validation Summary**: `valid=True`, `segments=8`, `sentence_edits=6`, `terminology_consistency_rate=1.0`, `numeric_and_unit_conservation_rate=1.0`, `citation_and_ref_conservation_rate=1.0`, `hedge_and_polarity_conservation_rate=1.0`

## 2. Complete Polished Manuscript (`polished_full_text`)

### 1. Abstract

We investigated selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed-bed reactor [1,2]. Compared with monometallic In/CeO2, the dual-site Pt-In/CeO2 catalyst achieves a substantial improvement in methanol space-time yield (STY) while suppressing the reverse water-gas shift (RWGS) side reaction.

### 2. Materials and Experimental Methods

The dual-site Pt-In/CeO2 catalysts were synthesized via sequential wet impregnation on CeO2 nanorods (BET surface area 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt [3]. After the catalysts were pre-reduced at 300 C in pure H2 for 2 h, steady-state kinetic runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and a gas hourly space velocity (GHSV) of 24,000 mL/(g*h) across N = 3 independent batches.

### 3. Results and Discussion

At 260 C and 3.0 MPa, the dual-site Pt-In/CeO2 catalyst achieved a CO2 conversion of 18.4 +/- 0.6% and a methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h). In situ DRIFTS observations suggest that atomic Pt promotion may partially lower the H2 dissociation barrier without accelerating RWGS. Omitting the 300 C H2 pre-reduction step reduces methanol selectivity to below 50%.

### 4. Limitations and Conclusions

Although dual-site Pt-In/CeO2 maintains stable methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C, where InOx migration appears to partially encapsulate the Pt sites and reduces the space-time yield (STY) by 42%. Furthermore, tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4].

## 3. Locked Terminology & Bilingual Alignment Table (`terminology_glossary` — 说得像)

| Term ID | Canonical Term | Bilingual Equivalent | Abbreviation | First Mention Format | Rejected Variants | Policy Note |
|---|---|---|---|---|---|---|
| `term-01` | **dual-site Pt-In/CeO2** | 双位点 Pt-In/CeO2 催化剂 | `-` | `dual-site Pt-In/CeO2` | `double-point Pt-In/CeO2`, `twin-site Pt-In/CeO2` | Unify 'double-point Pt-In/CeO2' to canonical catalysis terminology 'dual-site Pt-In/CeO2' across all sections. |
| `term-02` | **space-time yield** | 时空产率 (STY) | `STY` | `space-time yield (STY)` | `space time yield` | Hyphenate 'space-time yield (STY)' consistently. |
| `term-03` | **fixed-bed reactor** | 固定床反应器 | `-` | `fixed-bed reactor` | `fixed bed reactor` | Hyphenate compound modifier 'fixed-bed reactor' consistently. |

## 4. Paragraph-by-Paragraph Comparison & Sentence-Level Edit Rationales (`polished_segments` & `change_log` — 改得对 / 没改坏 / 讲得清)

### [seg-01] Anchor `md-p0001` (1. Abstract)

- **Original Draft (`original_text`)**: 1. Abstract
- **Polished Version (`polished_text`)**: 1. Abstract
- **Hedge & Claim Conservation**: Unchanged section heading.

### [seg-02] Anchor `md-p0002` (1. Abstract)

- **Original Draft (`original_text`)**: We made a deep investigation on selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed bed reactor [1,2]. Compare with monometallic In/CeO2, the double-point Pt-In/CeO2 catalyst gets a very huge improvement in methanol space time yield (STY) while suppressing reverse water-gas shift (RWGS).
- **Polished Version (`polished_text`)**: We investigated selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed-bed reactor [1,2]. Compared with monometallic In/CeO2, the dual-site Pt-In/CeO2 catalyst achieves a substantial improvement in methanol space-time yield (STY) while suppressing the reverse water-gas shift (RWGS) side reaction.
- **Hedge & Claim Conservation**: Conserved citations [1,2] and comparative scope while eliminating Chinglish nominalization ('made a deep investigation on'), colloquial booster ('very huge'), and terminology drift ('double-point Pt-In/CeO2').
  - **`seg-02-e01`** [`chinglish_de_nominalization`, `punctuation_and_formatting`, `citation_and_symbol_protection`]: "We made a deep investigation on selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed bed reactor [1,2]." -> "We investigated selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed-bed reactor [1,2]." | **Rationale**: Replaced redundant Chinglish nominalization ('made a deep investigation on') with the direct academic verb 'investigated' and hyphenated 'fixed-bed reactor' while preserving [1,2].
  - **`seg-02-e02`** [`grammar_syntax`, `terminology_unification`, `academic_register_tone`]: "Compare with monometallic In/CeO2, the double-point Pt-In/CeO2 catalyst gets a very huge improvement in methanol space time yield (STY) while suppressing reverse water-gas shift (RWGS)." -> "Compared with monometallic In/CeO2, the dual-site Pt-In/CeO2 catalyst achieves a substantial improvement in methanol space-time yield (STY) while suppressing the reverse water-gas shift (RWGS) side reaction." | **Rationale**: Corrected participial phrase ('Compare with' -> 'Compared with'), unified 'double-point Pt-In/CeO2' to locked term 'dual-site Pt-In/CeO2', hyphenated 'space-time yield (STY)', and replaced colloquial 'gets a very huge improvement' with 'achieves a substantial improvement'.

### [seg-03] Anchor `md-p0003` (2. Materials and Experimental Methods)

- **Original Draft (`original_text`)**: 2. Materials and Experimental Methods
- **Polished Version (`polished_text`)**: 2. Materials and Experimental Methods
- **Hedge & Claim Conservation**: Unchanged section heading.

### [seg-04] Anchor `md-p0004` (2. Materials and Experimental Methods)

- **Original Draft (`original_text`)**: The dual-site Pt-In/CeO2 catalysts were synthesized by sequential wet impregnation on CeO2 nanorods (BET surface area 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt [3]. Having pre-reduced at 300 C in pure H2 for 2 h, steady-state runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and gas hourly space velocity (GHSV) = 24,000 mL/(g*h) across N = 3 batches.
- **Polished Version (`polished_text`)**: The dual-site Pt-In/CeO2 catalysts were synthesized via sequential wet impregnation on CeO2 nanorods (BET surface area 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt [3]. After the catalysts were pre-reduced at 300 C in pure H2 for 2 h, steady-state kinetic runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and a gas hourly space velocity (GHSV) of 24,000 mL/(g*h) across N = 3 independent batches.
- **Hedge & Claim Conservation**: Conserved all synthesis loadings (84 m2/g, 2.0 wt% In, 0.25 wt% Pt), citation [3], pretreatment parameters (300 C, 2 h), and operating conditions (260 C, 3.0 MPa, GHSV = 24,000 mL/(g*h), N = 3).
  - **`seg-04-e01`** [`grammar_syntax`, `academic_register_tone`]: "Having pre-reduced at 300 C in pure H2 for 2 h, steady-state runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and gas hourly space velocity (GHSV) = 24,000 mL/(g*h) across N = 3 batches." -> "After the catalysts were pre-reduced at 300 C in pure H2 for 2 h, steady-state kinetic runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and a gas hourly space velocity (GHSV) of 24,000 mL/(g*h) across N = 3 independent batches." | **Rationale**: Resolved the dangling modifier ('Having pre-reduced..., steady-state runs were conducted' implied the runs were pre-reduced) by introducing an explicit passive temporal clause ('After the catalysts were pre-reduced...').

### [seg-05] Anchor `md-p0005` (3. Results and Discussion)

- **Original Draft (`original_text`)**: 3. Results and Discussion
- **Polished Version (`polished_text`)**: 3. Results and Discussion
- **Hedge & Claim Conservation**: Unchanged section heading.

### [seg-06] Anchor `md-p0006` (3. Results and Discussion)

- **Original Draft (`original_text`)**: At 260 C and 3.0 MPa, the double-point Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h). In-situ DRIFTS observations suggest that atomic Pt promotion may partially lower the H2 dissociation barrier without accelerating RWGS. Omitting the 300 C H2 pre-reduction step makes methanol selectivity drop below 50%.
- **Polished Version (`polished_text`)**: At 260 C and 3.0 MPa, the dual-site Pt-In/CeO2 catalyst achieved a CO2 conversion of 18.4 +/- 0.6% and a methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h). In situ DRIFTS observations suggest that atomic Pt promotion may partially lower the H2 dissociation barrier without accelerating RWGS. Omitting the 300 C H2 pre-reduction step reduces methanol selectivity to below 50%.
- **Hedge & Claim Conservation**: Strictly conserved the tentative epistemic hedges ('suggest that', 'may partially lower') for the DRIFTS mechanistic hypothesis, negation ('without', 'Omitting'), and exact metrics (18.4 +/- 0.6%, 81.2%, 0.68 g_MeOH/(g_cat*h), 300 C, 50%).
  - **`seg-06-e01`** [`terminology_unification`, `grammar_syntax`]: "At 260 C and 3.0 MPa, the double-point Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)." -> "At 260 C and 3.0 MPa, the dual-site Pt-In/CeO2 catalyst achieved a CO2 conversion of 18.4 +/- 0.6% and a methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)." | **Rationale**: Unified drifting term 'double-point Pt-In/CeO2' to locked 'dual-site Pt-In/CeO2 catalyst' and added parallel indefinite article 'a methanol selectivity'.
  - **`seg-06-e02`** [`hedge_and_modality_conservation`, `academic_register_tone`]: "In-situ DRIFTS observations suggest that atomic Pt promotion may partially lower the H2 dissociation barrier without accelerating RWGS. Omitting the 300 C H2 pre-reduction step makes methanol selectivity drop below 50%." -> "In situ DRIFTS observations suggest that atomic Pt promotion may partially lower the H2 dissociation barrier without accelerating RWGS. Omitting the 300 C H2 pre-reduction step reduces methanol selectivity to below 50%." | **Rationale**: Standardized Latin phrase 'In situ' (unhyphenated), preserved tentative mechanistic hedging ('suggest that... may partially lower'), and replaced informal causative 'makes methanol selectivity drop' with 'reduces methanol selectivity to'.

### [seg-07] Anchor `md-p0007` (4. Limitations and Conclusions)

- **Original Draft (`original_text`)**: 4. Limitations and Conclusions
- **Polished Version (`polished_text`)**: 4. Limitations and Conclusions
- **Hedge & Claim Conservation**: Unchanged section heading.

### [seg-08] Anchor `md-p0008` (4. Limitations and Conclusions)

- **Original Draft (`original_text`)**: Although dual-site Pt-In/CeO2 maintains stable methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C where InOx migration appears to partially encapsulate Pt sites and reduces space-time yield (STY) by 42%. Furthermore, tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4].
- **Polished Version (`polished_text`)**: Although dual-site Pt-In/CeO2 maintains stable methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C, where InOx migration appears to partially encapsulate the Pt sites and reduces the space-time yield (STY) by 42%. Furthermore, tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4].
- **Hedge & Claim Conservation**: Conserved concessive boundary ('Although... over 100 h at 260 C'), thermal failure threshold ('above 320 C'), tentative encapsulation hedge ('appears to partially encapsulate'), 42% STY drop, negation ('was not evaluated'), and citation [4].
  - **`seg-08-e01`** [`punctuation_and_formatting`, `grammar_syntax`, `hedge_and_modality_conservation`]: "Although dual-site Pt-In/CeO2 maintains stable methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C where InOx migration appears to partially encapsulate Pt sites and reduces space-time yield (STY) by 42%." -> "Although dual-site Pt-In/CeO2 maintains stable methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C, where InOx migration appears to partially encapsulate the Pt sites and reduces the space-time yield (STY) by 42%." | **Rationale**: Added non-restrictive comma before 'where', inserted definite articles ('the Pt sites', 'the space-time yield (STY)'), and strictly conserved the tentative modifier 'appears to partially encapsulate'.

## 5. Author Confirmation Checklist & Source Uncertainties (`uncertainty_and_gaps`)

- **[ambiguous_author_intent]** `md-p0008`: Tolerance to H2S flue-gas impurities (> 5 ppm) was explicitly not evaluated in the author's draft [4]; negative polarity was strictly conserved. (Action: Confirm whether future sulfur-poisoning test plans should be mentioned in the outlook.)
