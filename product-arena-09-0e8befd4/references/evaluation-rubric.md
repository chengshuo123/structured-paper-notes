# Nanopublication Quality Checklist, 20-Assertion Reusable Benchmark & Boundary Analysis

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic fixtures (a 2-page dual-column catalysis PDF, a synthetic JATS paragraph JSON, a synthetic JATS XML article, and a synthetic DOCX document). They do **not** claim official platform fixed-case results, DeepSeek 3×3 evaluation scores, or general benchmark superiority.

---

## 1. Self-Inspection Rubric & Quality Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can use this 12-item checklist to verify a Nanopublication extraction output against the four core problem dimensions of **阅读14｜Nanopublication：科研阅读：回答问题，也给出依据** (`product-arena-09-0e8befd4`):

| Dimension | Check ID | Verification Criterion | Machine Check in `nanopub_extract.py` | Pass Requirement |
|---|---|---|---|---|
| **拆得细** (Atomic Granularity) | `CHK-01` | Paragraphs and multi-clause conclusions are decomposed into individual Nanopublications (`nanopublications[]`) rather than stuffing an entire paragraph or `>=3` sentences into one assertion. | `is_compound_or_overbroad_statement` check (`<=360` chars and `<3` sentences). | `0` overbroad or multi-sentence paragraph dumps. |
| **拆得细** (Subject-Predicate-Object) | `CHK-02` | Every `assertion` specifies non-empty, canonically distinct `subject` and `object` connected by a controlled `predicate` and explicit `polarity`. | `canonical_term(subject) != canonical_term(object)` & `CONTROLLED_PREDICATES` check. | `0` empty fields or subject/object self-collisions. |
| **拆得细** (Condition & Denominator) | `CHK-03` | Quantitative assertions preserve experimental conditions (temperature, pressure, GHSV), sample sizes/denominators (`N`), error bars, and essential prerequisites (`conditions_or_scope`). | `numeric_tokens` extraction and unanchored-number warning check in `validate`. | Every quantitative assertion retains its experimental regime and denominator. |
| **对得上** (Minimal Verbatim Evidence) | `CHK-04` | Every `provenance.evidence_anchors[].quote` is a true, minimal sufficient verbatim substring of the referenced source anchor (`text`). | `verify_quote_in_anchor` (with Unicode minus `U+2212` normalization & ellipsis expansion). | 100% of cited quotes verified verbatim in their target source anchors. |
| **对得上** (Support Type Distinction) | `CHK-05` | `provenance.support_type` explicitly distinguishes `direct_evidence`, `indirect_inference`, `methodological_premise`, `boundary_limitation`, and `conflicting_evidence`. | `ALLOWED_SUPPORT_TYPES` check in `validate`. | Valid support classification and confidence rationale on every Nanopublication. |
| **对得上** (Anchor Existence) | `CHK-06` | Every Nanopublication cites one or more valid `anchor_id`s from `scaffold.json`. | `anchor_id in anchor_index` check in `validate`. | `0` missing or fabricated `anchor_id`s. |
| **追得回** (Page Basis Integrity) | `CHK-07` | Physical PDF pages (`1`-based) are cited for PDFs, whereas unpaginated sources (JATS XML/JSON, DOCX, Markdown) keep `"page": null` and cite `paragraph_id` (`anchor_id`). | `page_basis` check in `validate` & `--auto-repair`. | `0` fabricated page numbers on unpaginated sources. |
| **追得回** (Publication Provenance) | `CHK-08` | Every Nanopublication carries `publication_info` (`title`, `authors`, `year`, `doi`, `source_path`, `source_sha256`, `page_basis`, `version_or_stage`). | `publication_info` completeness check in `validate`. | Complete assertion -> quote -> anchor -> publication SHA-256 chain. |
| **读得懂** (Entity & Triple Deduplication) | `CHK-09` | `entity_glossary` normalizes `canonical_name` and `aliases`, and `nanopublications` contains no duplicate `(subject, predicate, object, condition)` tuples. | `seen_triple_sigs` and `entity_glossary` collision check in `validate`. | `0` duplicate assertion triples or colliding entity aliases. |
| **读得懂** (Multi-Format Reuse) | `CHK-10` | Output is available in machine-readable JSON (`result.json`), human-auditable Markdown (`nanopublications.md`), and tabular CSV (`nanopublications.csv`). | `validate --out-md --out-csv` & `compile`. | All three formats generated and consistent. |
| **契约合规** (Contract Fidelity) | `CHK-11` | Final `/app/output/result.json` preserves the exact input `case_id`, satisfies all required `output_contract` fields, and respects `additionalProperties: false`. | `init-partial`, `compile`, and `check_contract_schema`. | `0` contract schema errors. |
| **诚实边界** (Boundary & Conflict States) | `CHK-12` | Missing files (`missing_material`), unreadable scans (`unreadable`), untested parameters (`not_reported`), and intra-paper discrepancies (`conflicting`) are explicitly distinguished. | `ALLOWED_CLAIM_STATES` & `ALLOWED_RUN_STATUSES` check. | No guessed values for unreported or conflicting content. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `nanopub-extractor`

| Failure Mode on Scientific Papers | Unassisted Baseline Agent | Agent with `nanopub-extractor` (`parse_pdf.py` + `nanopub_extract.py`) |
|---|---|---|
| **Compound paragraph dumping (`拆不细`)** | Copies a whole 4-sentence results paragraph into a single `"claim"` field, mixing main findings, baseline numbers, and caveats. | Enforces atomic `(subject, predicate, object, conditions_or_scope)` decomposition; `validate` rejects any assertion with `>=3` sentences or `>360` chars. |
| **Condition & prerequisite loss** | Extracts *"Pt-In/CeO2 achieved 81.2% methanol selectivity"* while dropping the mandatory prerequisite (*"requires pre-reduction at 300 C in pure H2 for 2 h"*). | Decomposes prerequisites into dedicated `requires_condition` / `methodological_premise` Nanopublications and binds `conditions_or_scope` on every finding. |
| **Paraphrased or unlocatable evidence (`对不上`)** | Cites vague section names (*"Results section"*) or rewrites quotes with `"..."` gaps that fail substring checks. | Binds every assertion to `anchor_id` + physical `page` + verbatim `quote`; `--auto-repair` expands `"A ... B"` ellipsis spans into continuous verbatim substrings. |
| **Off-by-one anchor typos during long-context reading** | Copies a real quote from block `p0001-b0011` but labels it `p0001-b0012`, breaking downstream traceability. | `validate --auto-repair` and `compile --scaffold` uniquely match verbatim quotes (`>=10` chars) across `scaffold.json`, auto-aligning `anchor_id` and `page`. |
| **Fake page numbers on JATS XML / JSON / DOCX (`追不回`)** | Invents `"page": 1` on unpaginated publisher XML or Word manuscripts. | `scaffold` records `page_basis: "unpaginated"` and `validate` enforces `"page": null`. |
| **Strict `output_contract` mismatch (`读不懂`)** | Fails grading when `/input/case.json` requires `assertions`, `claims`, `nanopublications`, or `additionalProperties: false`. | `init-partial` writes an immediate schema-valid partial `result.json`, and `compile` projects the validated Nanopublications into the exact `output_contract`. |

---

## 3. Reusable 20-Item Atomic Nanopublication Exemplar Set (`20 条可复用科研断言样例集`)

The table below provides 20 standardized atomic Nanopublication exemplars across experimental catalysis, materials synthesis, operating conditions, comparative baselines, prerequisites, stability boundaries, untested gaps, and multi-format biomedical/computational literature for direct reuse and benchmarking:

| # | `nanopub_id` | Subject | Controlled Predicate | Object | Polarity | Conditions / Scope (`conditions_or_scope`) | Support Type |
|---:|---|---|---|---|---|---|---|
| 1 | `np-ex-01` | Atomic Pt promotion on In/CeO2 | `decreases` | H2 activation barrier without accelerating CO formation via RWGS | `positive` | CO2 hydrogenation below 300 C | `direct_evidence` |
| 2 | `np-ex-02` | Conventional oxide catalysts | `limited_by` | Low CO2 conversion below 300 C | `positive` | Direct CO2-to-methanol hydrogenation below 300 C | `direct_evidence` |
| 3 | `np-ex-03` | CeO2 nanorod support | `achieves_value` | BET specific surface area of 84 m2/g | `positive` | Sequential wet impregnation support material | `methodological_premise` |
| 4 | `np-ex-04` | Dual-site Pt-In/CeO2 catalyst | `synthesized_by` | Sequential wet impregnation with 2.0 wt% In and 0.25 wt% Pt on CeO2 nanorods | `positive` | N = 3 independent catalyst batches | `methodological_premise` |
| 5 | `np-ex-05` | Steady-state kinetic evaluation | `operated_at` | 220-300 C, 3.0 MPa total pressure, H2/CO2 molar ratio = 3:1, GHSV = 24,000 mL/(g*h) | `positive` | Stainless-steel fixed-bed reactor across N = 3 batches | `methodological_premise` |
| 6 | `np-ex-06` | Dual-site Pt-In/CeO2 catalyst | `achieves_value` | CO2 conversion of 18.4 +/- 0.6% | `positive` | 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h), N = 3 | `direct_evidence` |
| 7 | `np-ex-07` | Dual-site Pt-In/CeO2 catalyst | `achieves_value` | Methanol selectivity of 81.2% | `positive` | 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h) | `direct_evidence` |
| 8 | `np-ex-08` | Dual-site Pt-In/CeO2 catalyst | `achieves_value` | Methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h) | `positive` | 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h) | `direct_evidence` |
| 9 | `np-ex-09` | Monometallic baseline In/CeO2 | `achieves_value` | CO2 conversion of 9.1% and methanol selectivity of 64.5% | `positive` | Identical fixed-bed conditions at 260 C and 3.0 MPa | `direct_evidence` |
| 10 | `np-ex-10` | Monometallic baseline In/CeO2 | `achieves_value` | Methanol space-time yield (STY) of 0.27 g_MeOH/(g_cat*h) | `positive` | Identical fixed-bed conditions at 260 C and 3.0 MPa | `direct_evidence` |
| 11 | `np-ex-11` | Dual-site Pt-In/CeO2 catalyst | `outperforms` | Monometallic baseline In/CeO2 in methanol STY (0.68 vs. 0.27 g_MeOH/(g_cat*h), 2.52x) | `positive` | Steady-state CO2 hydrogenation at 260 C and 3.0 MPa | `indirect_inference` |
| 12 | `np-ex-12` | High methanol selectivity on Pt-In/CeO2 | `requires_condition` | Pre-reduction at 300 C in pure H2 for 2 h prior to reaction | `positive` | Pre-activation protocol before 260 C reaction run | `methodological_premise` |
| 13 | `np-ex-13` | Omitting 300 C H2 pre-reduction | `decreases` | Methanol selectivity to below 50% | `positive` | Unreduced Pt-In/CeO2 catalyst under reaction feed | `boundary_limitation` |
| 14 | `np-ex-14` | Dual-site Pt-In/CeO2 catalyst | `stabilizes` | Methanol synthesis performance over 100 h time-on-stream | `positive` | Continuous fixed-bed operation at 260 C and 3.0 MPa | `direct_evidence` |
| 15 | `np-ex-15` | Thermal excursion above 320 C | `causes` | Rapid sintering and InOx migration encapsulating Pt sites | `positive` | Operating temperature > 320 C | `boundary_limitation` |
| 16 | `np-ex-16` | InOx encapsulation of Pt sites above 320 C | `decreases` | Methanol space-time yield (STY) by 42% | `positive` | Thermal excursion above 320 C | `boundary_limitation` |
| 17 | `np-ex-17` | Dual-site Pt-In/CeO2 catalyst | `not_evaluated_for` | Tolerance to H2S or SO2 flue-gas impurities (> 5 ppm S) | `neutral` | Impurity poisoning matrix not tested in this study (`state: not_reported`) | `boundary_limitation` |
| 18 | `np-ex-18` | Pd/ZnO catalyst (JATS XML fixture) | `achieves_value` | CO2 conversion of 14.2% at 250 C | `positive` | JATS XML unpaginated source (`page: null`, `anchor_id: jats-p2`) | `direct_evidence` |
| 19 | `np-ex-19` | Cu-ZnO-Al2O3 catalyst (JATS XML fixture) | `achieves_value` | Methanol selectivity of 72.5% | `positive` | 240 C and 4.0 MPa (`page: null`, `anchor_id: xml-p1`) | `direct_evidence` |
| 20 | `np-ex-20` | Ni-Ga/SiO2 catalyst (DOCX fixture) | `achieves_value` | Methanol space-time yield (STY) of 0.54 g/(g*h) | `positive` | 230 C and 2.5 MPa (`page: null`, `anchor_id: docx-p0002`) | `direct_evidence` |
