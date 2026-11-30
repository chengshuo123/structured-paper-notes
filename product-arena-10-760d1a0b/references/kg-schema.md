# Scientific Literature Knowledge Graph — Field Dictionary, Controlled Predicates & Alignment Specification

This reference defines the multi-paper Literature Knowledge Graph schema (`sources`, `entities`, `relations`, `entity_alignments`, `queries`, `incremental_update_log`) enforced by `literature-kg-builder` (`scripts/kg_builder.py`).

## 1. Multi-Paper Source Registry (`sources[]`)

When `/input` provides `corpus-manifest.json`, `primary-material.json`, `secondary-material.json`, `material.json`, and `secondary-publisher.xml`, each paper must be registered as an independent source entry. **Never copy Paper 1's root `doi`, `title`, or `authors` onto Paper 2**:

```json
{
  "source_id": "paper-1",
  "role": "primary",
  "source_path": "primary-material.json",
  "source_sha256": "<64_hex_sha256>",
  "source_format": "jats_paragraph_json",
  "page_basis": "unpaginated",
  "title": "Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Nanorods",
  "doi": "10.1000/catal.2025.101",
  "year": 2025,
  "authors": ["Lin Chen", "Mei Zhao"],
  "license": "CC-BY-4.0"
}
```
- When `page_basis` is `"unpaginated"`, every evidence anchor from that source must keep `"page": null` and cite `source_id` + `paragraph_id` (`anchor_id`).

---

## 2. Scientific Entity Nodes (`entities[]`) — `抽得准`

Allowed `category` values:
- `researcher`: Author group or cited investigator.
- `material`: Catalyst, chemical compound, alloy, biological sample, or substrate.
- `method`: Synthesis protocol, algorithm, architecture, or analytical technique.
- `task`: Scientific objective, catalytic reaction, clinical endpoint, or benchmark task.
- `metric`: Quantitative performance indicator (e.g., `CO2 conversion`, `Methanol Space-Time Yield (STY)`).
- `dataset`: Cohort, corpus, benchmark split, or experimental batch series.
- `condition`: Reactor regime, temperature/pressure window, pretreatment, or sample size denominator (`N`).
- `finding_or_conclusion`: Key mechanistic or empirical conclusion node.

Allowed `discourse_role` values:
- `author_claim`: Primary experimental finding, material, or method reported by the authors of the paper.
- `literature_citation`: Prior work or baseline cited from external references (must not be confused with the authors' own experimental results).
- `background_fact`: General domain premise stated in the introduction.

---

## 3. Directed Relation Edges (`relations[]`) — `连得对`

Every relation edge is directed (`head_entity_id` -> `predicate` -> `tail_entity_id`) and scoped by `conditions_or_scope`, `evidence_strength` (`strong_direct` | `moderate_contextual` | `weak_or_cited` | `conflicting`), and `evidence_anchors`:

| Controlled Predicate | Accepted Synonyms | Scientific Usage |
|---|---|---|
| `uses` | `utilizes`, `applies`, `employs`, `adopts` | Method/study uses a material, protocol, or instrument. |
| `evaluates_on` | `tested_on`, `measured_on`, `benchmarked_on` | Material/method is evaluated on a task, reaction, or dataset. |
| `achieves_value` | `reaches`, `measures`, `has_value`, `exhibits`, `reports` | Subject attains a quantitative metric/value under `conditions_or_scope`. |
| `outperforms` | `exceeds`, `surpasses` | Subject achieves a superior metric relative to a comparator under stated conditions. |
| `improves` | `increases`, `enhances`, `boosts`, `accelerates` | Subject increases a rate, yield, or metric. |
| `decreases` | `reduces`, `lowers`, `suppresses`, `inhibits` | Subject lowers a barrier, side reaction, or error rate. |
| `causes` | `induces`, `leads_to`, `triggers` | Direct mechanistic or causal relationship demonstrated by evidence. |
| `requires_condition` | `requires`, `depends_on`, `operated_at`, `synthesized_by` | Mandatory pretreatment, synthesis condition, or operating regime. |
| `compared_with` | `compares`, `versus` | Explicit experimental comparison between two materials/methods. |
| `supports` | `confirms`, `validates`, `consistent_with` | Finding or paper supports a hypothesis or cross-paper trend. |
| `contradicts` | `conflicts_with`, `refutes`, `inconsistent_with` | Direct empirical disagreement or incompatible result (`state: "conflicting"`). |
| `limited_by` | `degrades_under`, `constrained_by` | Operational failure threshold or deactivation regime. |
| `not_reported_for` | `not_evaluated_for`, `untested_for` | Parameter or condition explicitly not tested (`state: "not_reported"`). |
| `co_occurs_without_direct_relation` | — | Explicit negative/boundary edge recording that two co-occurring terms have no direct causal or comparative relation. |

---

## 4. Cross-Paper Entity Alignment & Non-Merge Ledger (`entity_alignments[]`) — `对得齐`

Each entry in `entity_alignments` documents why candidate terms across or within papers were merged or kept distinct:
- `merged_alias`: Full name and abbreviation (e.g., `"Reverse Water-Gas Shift"` and `"RWGS"`, or `"Methanol Space-Time Yield"` and `"STY"`) refer to the exact same scientific concept/metric across Paper 1 and Paper 2.
- `distinct_homonym_or_instance`: Two papers use the same generic material/method term (e.g., `"In/CeO2 catalyst"` or `"CeO2 support"`), but Paper 1 synthesized CeO2 nanorods (`BET 84 m2/g`, `260 C`, `3.0 MPa`) whereas Paper 2 synthesized CeO2 nanocubes (`BET 52 m2/g`, `300 C`, `2.0 MPa`). They **must remain separate entity instances** (`ent-p1-inceo2` vs. `ent-p2-inceo2`) so their numerical results are never falsely merged.
- `conflicting_across_papers`: Two papers report opposite effects or incompatible values under comparable regimes; both claims and their respective `source_id` + `paragraph_id` anchors are preserved.
- `incremental_new_entity`: New entity introduced by `secondary-material.json` while preserving all existing `primary-material.json` entity IDs unchanged.

---

## 5. Executable Graph Queries (`queries[]` >= 3) — `查得到、回得去`

Every Knowledge Graph deliverable must include at least **3 executed queries**, each containing:
- `query_id`, `query_type`, and `question`
- `subgraph_entity_ids` and `subgraph_relation_ids` (all IDs must exist in `entities[]` and `relations[]`)
- `answer_summary` (citing exact `source_id:paragraph_id` anchors and experimental conditions)
- `supporting_evidence` (verbatim quotes with `source_id` and `paragraph_id`)
- `undetermined_or_not_reported` (explicit statement of what cannot be concluded or compared across the papers)
