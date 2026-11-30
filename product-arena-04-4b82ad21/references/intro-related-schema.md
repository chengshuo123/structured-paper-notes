# Introduction & Related Work — Field Dictionary, Comparative Taxonomy & Closed-World Citation Specification

This reference defines the schema (`manuscript_text`, `research_background`, `related_work_taxonomy`, `research_gaps`, `contributions`, `citation_registry`) enforced by `intro-related-work-writer` (`scripts/write_intro_related.py`).

## 1. Research Background (`research_background` — `立得住`)

- `domain_context`: Concrete research lineage and application setting grounded in supplied materials.
- `concrete_technical_bottleneck`: Specific thermodynamic, kinetic, algorithmic, or methodological bottleneck (e.g., competing endothermic RWGS side reaction and H2 activation barrier below 300 C), backed by verbatim `evidence_anchors`.
- `why_timely_and_important`: Why overcoming this specific bottleneck is necessary now.
- `avoided_boilerplate_check`: Must be `true`; generic filler without technical grounding is rejected by `validate`.

---

## 2. Comparative Related Work Taxonomy (`related_work_taxonomy[]` — `分得清`)

Instead of listing papers one by one in chronological order (*"A did X. B did Y. C did Z."*), organize cited papers into **at least 2 comparative technical-route groups**:
- `group_id` & `route_name`: Identifier and technical paradigm name (e.g., `"route-01: Conventional Cu-Based Oxide Catalysts"`, `"route-02: Reducible In2O3/CeO2 & Precious-Metal Promoted Systems"`).
- `comparison_dimension`: The explicit axis along which works in this route are compared (e.g., `"Low-temperature H2 activation vs. hydrothermal sintering stability and CO suppression"`).
- `included_ref_ids`: List of `ref_id`s from `citation_registry[]`.
- `comparative_synthesis`, `shared_strengths`, and `shared_limitations`: Cross-paper synthesis preserving each paper's exact operating conditions and quantitative limits.

---

## 3. Literature-Derived Research Gaps (`research_gaps[]` — `说得实`)

Every research gap must be deductively derived from the limitations of the cited works:
- `gap_id` & `gap_statement`
- `derived_from_ref_ids`: Non-empty list of `ref_id`s in `citation_registry[]` whose limitations establish this gap.
- `limitation_premise`: Exact limitation or contradiction in those cited references.
- `how_this_work_addresses`: Specific mechanism/design in the current paper that resolves this gap.
- `claim_type`: `"evidence_derived_fact"` (directly stated in cited literature) vs. `"author_analytical_judgment"` (explicitly marked synthesis by the authors).

---

## 4. 1-to-1 Contribution-to-Evidence Mapping (`contributions[]`) & Closed-World Citations (`citation_registry[]` — `对得上`)

- Every entry in `contributions[]` links to `target_gap_id`, names the exact `corresponding_method_or_section` and `corresponding_figure_table_or_metric` (e.g., `"Section 2 Sequential Wet Impregnation; Table 1 / Section 3: 18.4 +/- 0.6% CO2 conversion, 81.2% methanol selectivity, STY = 0.68 g_MeOH/(g_cat*h) at 260 C, 3.0 MPa, N = 3"`), and states `scope_and_non_overclaim_boundary` (e.g., `"Valid at 220-300 C under sulfur-free feed; degrades above 320 C and untested for >5 ppm H2S"`).
- Every entry in `citation_registry[]` must carry a verbatim `evidence_anchors[].quote` from the supplied `/input` files (`0` fabricated external references).
