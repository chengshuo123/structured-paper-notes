# Literature Knowledge Graph Quality Checklist, Multi-Paper Alignment Rubric & Benchmark

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic fixtures (a two-paper JATS JSON/XML corpus with `corpus-manifest.json`, `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`, plus synthetic PDF and DOCX fixtures). They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Quality Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can verify any Literature Knowledge Graph output against the four core dimensions of **阅读15｜文献知识图谱构建** (`product-arena-10-760d1a0b`):

| Dimension | Check ID | Verification Criterion | Machine Check in `kg_builder.py` | Pass Requirement |
|---|---|---|---|---|
| **抽得准** (Grounded Entities) | `KG-CHK-01` | Every entity (`researcher`, `material`, `method`, `task`, `metric`, `dataset`, `condition`, `finding_or_conclusion`) occurs in the supplied papers and binds to `source_id` + `paragraph_id` + verbatim `quote`. | `check_evidence_list` & `ALLOWED_ENTITY_CATEGORIES` check. | 100% of entities backed by verbatim source quotes. |
| **抽得准** (Discourse Role) | `KG-CHK-02` | Entities and relations distinguish `author_claim` (this paper's own work) from `literature_citation` (prior work cited in background/related work). | `ALLOWED_DISCOURSE_ROLES` validation. | `0` literature citations misclassified as author experimental results. |
| **连得对** (Directed & Scoped Edges) | `KG-CHK-03` | Every relation specifies `head_entity_id`, controlled `predicate`, `tail_entity_id`, `direction: "directed"`, `conditions_or_scope` (temperature, pressure, sample size `N`), and `evidence_strength`. | `entity_id_map` lookup, `CONTROLLED_PREDICATES`, and self-loop rejection. | `0` dangling node IDs, self-loops, or condition-stripped quantitative edges. |
| **对得齐** (Distinct Multi-Paper Provenance) | `KG-CHK-04` | `sources[]` preserves distinct `source_id`, `doi`, `title`, `authors`, `source_sha256`, and `license` for Paper 1 (`primary-material.json`) and Paper 2 (`secondary-material.json`). | Duplicate cross-paper `doi` / `title` rejection in `validate_kg`. | Paper 1 root DOI/title/authors never copied onto Paper 2. |
| **对得齐** (Alias Merge vs. Non-Merge) | `KG-CHK-05` | `entity_alignments[]` documents both true concept alias merges (`merged_alias`) and non-merge boundaries (`distinct_homonym_or_instance` / `conflicting_across_papers`) when two papers use the same generic material/method name under different physical samples or conditions. | `entity_alignments` completeness & `ALLOWED_ALIGNMENT_DECISIONS` check. | Explicit rationale and verbatim anchors for both merged aliases and non-merged physical instances. |
| **查得到** (>=3 Executed Graph Queries) | `KG-CHK-06` | `queries[]` provides at least 3 executed queries returning `subgraph_entity_ids`, `subgraph_relation_ids`, `answer_summary`, `supporting_evidence`, and `undetermined_or_not_reported`. | `len(queries) >= 3` and subgraph ID existence check in `validate_kg` + `kg_builder.py query`. | `>= 3` verified queries with subgraph evidence and undetermined boundaries. |
| **回得去** (Unpaginated JATS Integrity) | `KG-CHK-07` | JATS paragraph anchors without physical PDF pages record `page_basis: "unpaginated"` and `"page": null`, citing exact `source_id` and `paragraph_id`. | `page_basis` check and `--auto-repair` reset of fake page numbers. | `0` fabricated PDF page numbers on JATS paragraph sources. |
| **增量与契约** (Incremental & Contract Fidelity) | `KG-CHK-08` | `incremental_update_log` records retained vs. newly added entity IDs when Paper 2 joins Paper 1, and `compile` satisfies `/input/case.json` `output_contract`. | `init-partial`, `compile`, and `check_contract_schema`. | `0` contract schema errors. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `literature-kg-builder`

| Failure Mode on Multi-Paper Corpora | Unassisted Baseline Agent | Agent with `literature-kg-builder` (`kg_builder.py`) |
|---|---|---|
| **Root DOI/Title/Authors copied to Paper 2** | Applies Paper 1's root metadata to all nodes and edges from `secondary-material.json`. | `scaffold` parses `corpus-manifest.json` + `secondary-material.json` + `secondary-publisher.xml` into distinct `sources[]`, and `validate` rejects cross-paper DOI/title duplication. |
| **False cross-paper merging of physical samples (`对不齐`)** | Sees `"In/CeO2"` in both Paper 1 (nanorods at 260 C, 3.0 MPa) and Paper 2 (nanocubes at 300 C, 2.0 MPa) and merges them into one node, averaging or conflating their conversion numbers. | `scaffold` flags `cross_paper_term_candidates`, and `entity_alignments[]` enforces `distinct_homonym_or_instance` with separate `instance_scope` nodes (`ent-p1-inceo2` vs. `ent-p2-inceo2`). |
| **Co-occurrence or literature review treated as direct edge (`连不对`)** | Connects a cited baseline from the Introduction as if the authors experimentally tested it. | Requires `discourse_role` (`author_claim` vs. `literature_citation`), `evidence_strength`, and verbatim `quote` verification on every directed relation. |
| **Fake PDF page numbers on JATS paragraphs (`回不去`)** | Writes `"page": 1` on JATS `paragraph_id` anchors. | Enforces `page_basis: "unpaginated"` and `"page": null` while preserving exact `source_id` + `paragraph_id`. |
| **Unexecutable or evidence-free queries (`查不到`)** | Writes prose answers without node/edge subgraph IDs or undetermined relation boundaries. | `kg_builder.py query` and `validate` enforce `>= 3` structured queries with `subgraph_entity_ids`, `subgraph_relation_ids`, `supporting_evidence`, and `undetermined_or_not_reported`. |
