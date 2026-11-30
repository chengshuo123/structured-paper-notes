# Scientific Literature Knowledge Graph & Evidence Report

## 1. Corpus Sources & Validation Summary (`sources`)

- **Case ID**: `synthetic-kg-example-01` | **Status**: `success`
- **Validation Summary**: `valid=True`, `sources=2`, `entities=9`, `relations=8`, `alignments=3`, `queries=3`, `verified_evidence_refs=35`

- **`paper-1`** (`primary`, `primary-material.json`, `page_basis=unpaginated`): **Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Nanorods** | DOI: `10.1000/catal.2025.101` | Year: `2025` | Authors: Lin Chen, Mei Zhao
- **`paper-2`** (`secondary`, `secondary-material.json`, `page_basis=unpaginated`): **High-Temperature CO2 Conversion on Monometallic In/CeO2 Nanocubes Under Sulfur-Free Feed** | DOI: `10.1000/catal.2026.208` | Year: `2026` | Authors: Victor Gomez, Hannah Park

## 2. Research Focus & Graph Synthesis

- **Focus**: Construct a multi-paper Literature Knowledge Graph across Paper 1 (Pt-In/CeO2 & In/CeO2 nanorods at 260 C, 3.0 MPa) and Paper 2 (In/CeO2 nanocubes at 300 C, 2.0 MPa), resolving shared concept aliases vs. non-merged physical catalyst instances and executing 3 graph queries.
- **Synthesized Answer**: The multi-paper Literature Knowledge Graph links 9 entities and 8 directed relations across Paper 1 (DOI 10.1000/catal.2025.101) and Paper 2 (DOI 10.1000/catal.2026.208). While metric/reaction concepts (STY, RWGS, CO2 hydrogenation) align across both papers [align-01, align-02], the two In/CeO2 catalysts are explicitly kept as distinct physical instances (ent-02 nanorod In/CeO2 at 260 C/3.0 MPa vs. ent-03 nanocube 5.0 wt% In/CeO2 at 300 C/2.0 MPa) [align-03]. Queries q-01..q-03 confirm Pt-In/CeO2 outperforms nanorod In/CeO2 (STY 0.68 vs. 0.27 g_MeOH/(g_cat*h)) [p1-jats-03], nanocube In/CeO2 reaches STY 0.41 g_MeOH/(g_cat*h) at 300 C [p2-jats-02], and H2S tolerance remains untested in both papers.

## 3. Knowledge Graph Entity Nodes (`entities`)

| Entity ID | Category | Canonical Name | Aliases | Sources | Instance Scope | Discourse Role | Evidence Paragraphs |
|---|---|---|---|---|---|---|---|
| `ent-01` | `material` | **Dual-Site Pt-In/CeO2 Nanorod Catalyst** | dual-site Pt-In/CeO2, Pt-In/CeO2 | `paper-1` | Paper 1 bimetallic catalyst on CeO2 nanorods (BET 84 m2/g), pre-reduced at 300 C in H2 for 2 h (N=3). | `author_claim` | `paper-1:p1-jats-02` |
| `ent-02` | `material` | **Monometallic In/CeO2 Nanorod Baseline (Paper 1)** | reference In/CeO2, In/CeO2 on nanorods | `paper-1` | Paper 1 unpromoted reference In/CeO2 on CeO2 nanorods (BET 84 m2/g) tested at 260 C, 3.0 MPa, GHSV 24,000 mL/(g*h). | `author_claim` | `paper-1:p1-jats-03` |
| `ent-03` | `material` | **Monometallic In/CeO2 Nanocube Catalyst (Paper 2)** | nanocube In/CeO2, 5.0 wt% In/CeO2 nanocubes | `paper-2` | Paper 2 monometallic 5.0 wt% In/CeO2 on hydrothermal CeO2 nanocubes (BET 52 m2/g) tested at 300 C, 2.0 MPa, GHSV 12,000 mL/(g*h) (N=4). | `author_claim` | `paper-2:p2-jats-01` |
| `ent-04` | `material` | **Commercial Cu-ZnO-Al2O3 Catalyst (Cited Baseline)** | Cu-ZnO-Al2O3 | `paper-1` | Literature-cited commercial reference mentioned via Smith et al. (2022), not experimentally tested by Paper 1 authors. | `literature_citation` | `paper-1:p1-jats-01` |
| `ent-05` | `task` | **CO2 Hydrogenation to Methanol** | Direct CO2 hydrogenation to methanol, CO2 conversion | `paper-1`, `paper-2` | Shared catalytic reaction task across Paper 1 and Paper 2. | `author_claim` | `paper-1:p1-jats-01`, `paper-2:p2-jats-02` |
| `ent-06` | `task` | **Reverse Water-Gas Shift** | RWGS, reverse water-gas shift (RWGS) | `paper-1`, `paper-2` | Shared competing CO-forming side reaction concept across Paper 1 and Paper 2. | `author_claim` | `paper-1:p1-jats-01`, `paper-2:p2-jats-02` |
| `ent-07` | `metric` | **Methanol Space-Time Yield** | STY, methanol space-time yield (STY) | `paper-1`, `paper-2` | Shared quantitative productivity metric (g_MeOH/(g_cat*h)) across Paper 1 and Paper 2. | `author_claim` | `paper-1:p1-jats-03`, `paper-2:p2-jats-02` |
| `ent-08` | `condition` | **300 C Pure H2 Pre-Reduction Protocol (2 h)** | pre-reduced at 300 C in pure H2 for 2 h | `paper-1` | Paper 1 catalyst activation condition across N = 3 batches. | `author_claim` | `paper-1:p1-jats-02` |
| `ent-09` | `condition` | **H2S Impurity Tolerance (> 5 ppm)** | H2S poisoning, H2S impurities (> 5 ppm) | `paper-1`, `paper-2` | Unreported/untested sulfur poisoning condition across both papers. | `author_claim` | `paper-1:p1-jats-03`, `paper-2:p2-jats-02` |

## 4. Knowledge Graph Directed Relations (`relations`)

| Relation ID | Head Entity | Directed Predicate | Tail Entity | State & Strength | Conditions / Scope | Evidence Paragraphs & Verbatim Quotes |
|---|---|---|---|---|---|---|
| `rel-01` | `ent-01` (Dual-Site Pt-In/CeO2 Nanorod Catalyst) | **`requires_condition`** | `ent-08` (300 C Pure H2 Pre-Reduction Protocol (2 h)) | `reported` / `strong_direct` | CeO2 nanorod support (BET 84 m2/g), N = 3 batches. | `paper-1:p1-jats-02`: "Dual-site Pt-In/CeO2 and reference In/CeO2 catalysts were synthesized on CeO2 nanorods (BET surface area 84 m2/g) and pre-reduced at 300 C in pure H2 for 2 h across N = 3 batches." |
| `rel-02` | `ent-01` (Dual-Site Pt-In/CeO2 Nanorod Catalyst) | **`achieves_value`** | `ent-07` (Methanol Space-Time Yield) | `reported` / `strong_direct` | STY = 0.68 g_MeOH/(g_cat*h) and CO2 conversion = 18.4 +/- 0.6% at 260 C, 3.0 MPa, GHSV = 24,000 mL/(g*h), N = 3. | `paper-1:p1-jats-03`: "At 260 C and 3.0 MPa (GHSV = 24,000 mL/(g*h)), dual-site Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)" |
| `rel-03` | `ent-01` (Dual-Site Pt-In/CeO2 Nanorod Catalyst) | **`outperforms`** | `ent-02` (Monometallic In/CeO2 Nanorod Baseline (Paper 1)) | `reported` / `strong_direct` | At 260 C, 3.0 MPa, GHSV = 24,000 mL/(g*h): Pt-In/CeO2 (18.4% conversion, STY 0.68) vs. nanorod In/CeO2 (9.1% conversion, STY 0.27). | `paper-1:p1-jats-03`: "outperforming reference In/CeO2 on nanorods (CO2 conversion 9.1%, STY = 0.27 g_MeOH/(g_cat*h))." |
| `rel-04` | `ent-02` (Monometallic In/CeO2 Nanorod Baseline (Paper 1)) | **`achieves_value`** | `ent-07` (Methanol Space-Time Yield) | `reported` / `strong_direct` | STY = 0.27 g_MeOH/(g_cat*h) and CO2 conversion = 9.1% on CeO2 nanorods at 260 C, 3.0 MPa, GHSV = 24,000 mL/(g*h). | `paper-1:p1-jats-03`: "reference In/CeO2 on nanorods (CO2 conversion 9.1%, STY = 0.27 g_MeOH/(g_cat*h))." |
| `rel-05` | `ent-03` (Monometallic In/CeO2 Nanocube Catalyst (Paper 2)) | **`achieves_value`** | `ent-07` (Methanol Space-Time Yield) | `reported` / `strong_direct` | STY = 0.41 g_MeOH/(g_cat*h) and CO2 conversion = 15.8 +/- 0.5% on CeO2 nanocubes (5.0 wt% In) at 300 C, 2.0 MPa, GHSV = 12,000 mL/(g*h), N = 4. | `paper-2:p2-jats-02`: "At 300 C and 2.0 MPa, nanocube In/CeO2 reached a CO2 conversion of 15.8 +/- 0.5% and methanol space-time yield (STY) of 0.41 g_MeOH/(g_cat*h)" |
| `rel-06` | `ent-03` (Monometallic In/CeO2 Nanocube Catalyst (Paper 2)) | **`evaluates_on`** | `ent-06` (Reverse Water-Gas Shift) | `reported` / `strong_direct` | RWGS CO selectivity rose to 38.0% at 300 C and 2.0 MPa. | `paper-2:p2-jats-02`: "while reverse water-gas shift (RWGS) CO selectivity rose to 38.0%." |
| `rel-07` | `ent-04` (Commercial Cu-ZnO-Al2O3 Catalyst (Cited Baseline)) | **`limited_by`** | `ent-05` (CO2 Hydrogenation to Methanol) | `reported` / `weak_or_cited` | Literature review citation (Smith et al., 2022): commercial Cu-ZnO-Al2O3 deactivates rapidly above 280 C. | `paper-1:p1-jats-01`: "Prior review by Smith et al. (2022) noted that commercial Cu-ZnO-Al2O3 deactivates rapidly above 280 C." |
| `rel-08` | `ent-01` (Dual-Site Pt-In/CeO2 Nanorod Catalyst) | **`not_reported_for`** | `ent-09` (H2S Impurity Tolerance (> 5 ppm)) | `not_reported` / `strong_direct` | H2S impurity tolerance (> 5 ppm) was not evaluated in Paper 1 (nor in Paper 2 for nanocube In/CeO2). | `paper-1:p1-jats-03`: "Tolerance to H2S impurities (> 5 ppm) was not evaluated." ; `paper-2:p2-jats-02`: "Long-term stability beyond 50 h and H2S poisoning were not tested." |

## 5. Cross-Paper Entity Alignment & Non-Merge Conflict Ledger (`entity_alignments`)

- **`align-01`** [`merged_alias`] Surface forms: `methanol space-time yield (STY), STY, Methanol Space-Time Yield` -> Target IDs: `ent-07` (Sources: `paper-1, paper-2`): Both Paper 1 (p1-jats-03) and Paper 2 (p2-jats-02) define STY identically in units of g_MeOH/(g_cat*h). | **Boundary/Conflict Note**: Metric concept is merged as ent-07, but individual STY values remain bound to their respective paper-specific edges (rel-02, rel-04, rel-05).
- **`align-02`** [`merged_alias`] Surface forms: `reverse water-gas shift (RWGS), RWGS` -> Target IDs: `ent-06` (Sources: `paper-1, paper-2`): Standard chemical abbreviation RWGS refers to the same competing CO side reaction in both papers. | **Boundary/Conflict Note**: Concept merged into ent-06.
- **`align-03`** [`distinct_homonym_or_instance`] Surface forms: `reference In/CeO2 on nanorods (Paper 1), nanocube In/CeO2 (Paper 2)` -> Target IDs: `ent-02, ent-03` (Sources: `paper-1, paper-2`): Although both papers use the chemical formula 'In/CeO2', Paper 1 tests In/CeO2 on CeO2 nanorods (BET 84 m2/g) at 260 C, 3.0 MPa, GHSV 24,000 mL/(g*h), whereas Paper 2 tests 5.0 wt% In/CeO2 on hydrothermal CeO2 nanocubes (BET 52 m2/g) at 300 C, 2.0 MPa, GHSV 12,000 mL/(g*h). | **Boundary/Conflict Note**: Strictly prohibited from merging ent-02 and ent-03 or averaging their CO2 conversion (9.1% vs. 15.8%) and STY (0.27 vs. 0.41 g_MeOH/(g_cat*h)) across incompatible temperatures, pressures, and support morphologies.

## 6. Executed Graph Queries & Subgraph Evidence (`queries` >= 3)

### [q-01] (entity_centered) What quantitative methanol productivity (STY) and CO2 conversion does dual-site Pt-In/CeO2 achieve in Paper 1, and under what pretreatment and reaction conditions?
- **Result Subgraph Nodes**: `ent-01, ent-02, ent-07, ent-08` | **Result Subgraph Edges**: `rel-01, rel-02, rel-03`
- **Answer Summary**: In Paper 1 (10.1000/catal.2025.101), dual-site Pt-In/CeO2 on CeO2 nanorods (BET 84 m2/g, pre-reduced at 300 C in pure H2 for 2 h across N=3 batches [p1-jats-02]) achieves 18.4 +/- 0.6% CO2 conversion and STY = 0.68 g_MeOH/(g_cat*h) at 260 C, 3.0 MPa, and GHSV = 24,000 mL/(g*h), outperforming reference nanorod In/CeO2 (9.1% conversion, STY = 0.27 g_MeOH/(g_cat*h)) [p1-jats-03].
- **Undetermined / Not Reported Relations**: Performance of dual-site Pt-In/CeO2 at 300 C / 2.0 MPa or under H2S impurities (>5 ppm) is not reported.
  - Evidence `paper-1:p1-jats-02`: "pre-reduced at 300 C in pure H2 for 2 h across N = 3 batches."
  - Evidence `paper-1:p1-jats-03`: "At 260 C and 3.0 MPa (GHSV = 24,000 mL/(g*h)), dual-site Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)"

### [q-02] (cross_paper_comparison) Can the In/CeO2 catalyst results in Paper 1 and Paper 2 be merged into a single node, and how do their experimental regimes and performance differ?
- **Result Subgraph Nodes**: `ent-02, ent-03, ent-06, ent-07` | **Result Subgraph Edges**: `rel-04, rel-05, rel-06`
- **Answer Summary**: No — ent-02 (Paper 1 In/CeO2) and ent-03 (Paper 2 In/CeO2) cannot be merged [align-03]. Paper 1 evaluates In/CeO2 on CeO2 nanorods (BET 84 m2/g) at 260 C, 3.0 MPa, GHSV = 24,000 mL/(g*h) (9.1% CO2 conversion, STY = 0.27 g_MeOH/(g_cat*h)) [p1-jats-03], whereas Paper 2 evaluates 5.0 wt% In/CeO2 on CeO2 nanocubes (BET 52 m2/g) at 300 C, 2.0 MPa, GHSV = 12,000 mL/(g*h) across N=4 runs (15.8 +/- 0.5% CO2 conversion, STY = 0.41 g_MeOH/(g_cat*h), RWGS CO selectivity 38.0%) [p2-jats-01, p2-jats-02].
- **Undetermined / Not Reported Relations**: Direct head-to-head comparison of nanorod In/CeO2 vs. nanocube In/CeO2 under identical temperature, pressure, and GHSV was not performed in either paper.
  - Evidence `paper-1:p1-jats-03`: "reference In/CeO2 on nanorods (CO2 conversion 9.1%, STY = 0.27 g_MeOH/(g_cat*h))."
  - Evidence `paper-2:p2-jats-01`: "Monometallic In/CeO2 catalysts were prepared on hydrothermal CeO2 nanocubes (BET surface area 52 m2/g, 5.0 wt% In) and tested at 300 C and 2.0 MPa (GHSV = 12,000 mL/(g*h), N = 4 runs)."
  - Evidence `paper-2:p2-jats-02`: "At 300 C and 2.0 MPa, nanocube In/CeO2 reached a CO2 conversion of 15.8 +/- 0.5% and methanol space-time yield (STY) of 0.41 g_MeOH/(g_cat*h), while reverse water-gas shift (RWGS) CO selectivity rose to 38.0%."

### [q-03] (condition_and_gap_audit) Which relations in the graph represent literature citations rather than author experimental claims, and what durability or impurity tolerances remain unreported across both papers?
- **Result Subgraph Nodes**: `ent-01, ent-03, ent-04, ent-05, ent-09` | **Result Subgraph Edges**: `rel-07, rel-08`
- **Answer Summary**: Relation rel-07 (commercial Cu-ZnO-Al2O3 deactivating rapidly above 280 C) is a literature citation to Smith et al. (2022) in Paper 1 [p1-jats-01], not an experimental test by the authors. Across both papers, H2S impurity tolerance (>5 ppm) is explicitly unreported/untested [rel-08, p1-jats-03, p2-jats-02], and stability beyond 50 h is untested in Paper 2 [p2-jats-02].
- **Undetermined / Not Reported Relations**: Quantitative deactivation rate under H2S (>5 ppm) and >50 h stability for nanocube In/CeO2 are undetermined.
  - Evidence `paper-1:p1-jats-01`: "Prior review by Smith et al. (2022) noted that commercial Cu-ZnO-Al2O3 deactivates rapidly above 280 C."
  - Evidence `paper-1:p1-jats-03`: "Tolerance to H2S impurities (> 5 ppm) was not evaluated."
  - Evidence `paper-2:p2-jats-02`: "Long-term stability beyond 50 h and H2S poisoning were not tested."

## 7. Incremental Multi-Paper Graph Update Log (`incremental_update_log`)

- **base_source_id**: paper-1
- **added_source_id**: paper-2
- **retained_entity_ids**: ["ent-01", "ent-02", "ent-04", "ent-05", "ent-06", "ent-07", "ent-08", "ent-09"]
- **newly_added_entity_ids**: ["ent-03"]
- **cross_paper_merged_concept_ids**: ["ent-05", "ent-06", "ent-07", "ent-09"]
- **non_merged_instance_pairs**: [["ent-02", "ent-03"]]
- **conflict_disposition**: Preserved all Paper 1 entity IDs without renumbering when ingesting Paper 2; separated ent-02 (nanorod In/CeO2 at 260 C/3.0 MPa) from ent-03 (nanocube In/CeO2 at 300 C/2.0 MPa).

## 8. Uncertainty, Unreported Items & Conflict Log (`uncertainty_and_gaps`)

- **[not_reported]** `H2S_poisoning_and_long_term_stability`: H2S impurity tolerance (>5 ppm) was not evaluated in Paper 1 (p1-jats-03) or Paper 2 (p2-jats-02); stability beyond 50 h was not tested in Paper 2. (Action: Do not extrapolate sulfur tolerance or >50 h nanocube durability without experimental data.)
- **[unpaginated_jats_source]** `page_numbers`: Both primary-material.json and secondary-material.json use publisher JATS paragraph_ids without PDF pages; all evidence anchors preserve page=null. (Action: Trace evidence via source_id and paragraph_id.)
