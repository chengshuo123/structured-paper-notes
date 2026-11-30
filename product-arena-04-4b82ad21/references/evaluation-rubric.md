# Introduction & Related Work Quality Checklist, Comparative Taxonomy Rubric & Benchmark

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic literature package fixtures. They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Quality Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can verify any Introduction and Related Work deliverable against the four core dimensions of **写作08｜引言与相关工作写作** (`product-arena-04-4b82ad21`):

| Dimension | Check ID | Verification Criterion | Machine Check in `write_intro_related.py` | Pass Requirement |
|---|---|---|---|---|
| **立得住** (Bottleneck Background) | `IRW-CHK-01` | `research_background` establishes concrete domain context and technical bottlenecks backed by verbatim `evidence_anchors`, avoiding hollow boilerplate. | `BOILERPLATE_RE` & `check_evidence_list` in `validate_intro_related`. | `0` unanchored or boilerplate background statements. |
| **分得清** (Route Taxonomy) | `IRW-CHK-02` | `related_work_taxonomy[]` organizes cited papers into `>= 2` comparative technical-route groups with explicit `comparison_dimension`, `shared_strengths`, and `shared_limitations`. | `len(taxonomy) >= 2` and non-empty dimension/limitation checks. | `>= 2` technical-route groups comparing trade-offs rather than chronological abstract dumps. |
| **说得实** (Literature-Derived Gaps) | `IRW-CHK-03` | Every entry in `research_gaps[]` derives from valid `derived_from_ref_ids` in `citation_registry[]`, states `limitation_premise`, and distinguishes `evidence_derived_fact` vs. `author_analytical_judgment`. | `derived_from_ref_ids` existence and `ALLOWED_CLAIM_TYPES` check. | 100% of gaps deductively linked to cited literature limitations. |
| **对得上** (Contribution Alignment) | `IRW-CHK-04` | Every entry in `contributions[]` maps 1-to-1 to a `target_gap_id`, `corresponding_method_or_section`, `corresponding_figure_table_or_metric`, and `scope_and_non_overclaim_boundary`. | `target_gap_id in gap_id_map`, numeric token verification, and verbatim anchor check. | `0` ungrounded or overclaimed contribution statements. |
| **对得上** (Closed-World Citations) | `IRW-CHK-05` | Every reference in `citation_registry[]` is backed by a verbatim quote in `/input` (`evidence_anchors`), and every `ref_id` cited in taxonomy or gaps exists in `citation_registry[]`. | Closed-world `ref_id_map` and `verify_quote_in_anchor` check. | `0` fabricated or unanchored references. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `intro-related-work-writer`

| Failure Mode on Academic Writing | Unassisted Baseline Agent | Agent with `intro-related-work-writer` (`write_intro_related.py`) |
|---|---|---|
| **Hollow opening boilerplate (`立不住`)** | Starts with generic filler (*"In recent years, catalysis has attracted widespread attention..."*) disconnected from the paper's actual technical bottleneck. | Requires `concrete_technical_bottleneck` backed by verbatim source anchors and rejects boilerplate openings. |
| **Chronological abstract stitching (`分不清`)** | Lists papers sequentially (*"Smith (2021) did X. Lee (2022) did Y. Wang (2023) did Z."*) without comparing conditions or trade-offs. | Enforces `related_work_taxonomy[]` (`>= 2` technical routes) with explicit `comparison_dimension`, `shared_strengths`, and `shared_limitations`. |
| **Ungrounded research gaps (`说不实`)** | Claims *"However, no prior work has studied this problem"* without deriving the gap from specific operating limits of cited papers. | Requires every gap in `research_gaps[]` to bind to `derived_from_ref_ids` + `limitation_premise` + verbatim `evidence_anchors`. |
| **Hallucinated citations or overclaimed contributions (`对不上`)** | Invents external references not in `/input` or exaggerates contributions beyond the paper's actual tables/figures. | Enforces closed-world `citation_registry[]` (every reference must match an input anchor) and maps every contribution 1-to-1 to `corresponding_figure_table_or_metric` and `scope_and_non_overclaim_boundary`. |
