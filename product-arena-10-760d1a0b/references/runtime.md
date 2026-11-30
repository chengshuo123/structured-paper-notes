# Multi-Paper Runtime Adaptation, Output Contract Compiler & Fallback Guide

## 1. Platform Paths, Multi-Paper Input Package & Budget

- **Skill installation root**: `/skills/weekly-skill` (resolve `scripts/parse_pdf.py`, `scripts/kg_builder.py`, and `templates/kg-template.json` relative to `SKILL.md`).
- **Multi-Paper Input Package (`/input`)**:
  - `/input/case.json` and `/input/task.md`
  - `/input/corpus-manifest.json` — lists each paper's distinct `DOI`, `title`, `authors`, `source_sha256`, and `license`.
  - `/input/material.json` — combined index of paragraphs across both papers.
  - `/input/primary-material.json` — Paper 1 paragraphs (JATS `paragraph_id`).
  - `/input/secondary-material.json` — Paper 2 paragraphs (JATS `paragraph_id`).
  - `/input/secondary-publisher.xml` — original JATS XML for Paper 2 to cross-check linearized inline formulas/subscripts.
- **Workspace**: `/app/work` (`scaffold.json`, `sections_full.md`, `kg.json`).
- **Deliverable root**: `/app/output/result.json` plus companion artifacts (`knowledge_graph.md`, `kg_entities.csv`, `kg_relations.csv`, `validation_report.json`).
- **Execution budget**: Up to 64 model requests and 900 seconds total wall time. Always run `kg_builder.py init-partial --case /input/case.json --out /app/output/result.json` immediately after reading `/input/case.json`.

## 2. Adapting to `output_contract` via `init-partial` and `compile`

1. **Immediate Partial Checkpoint (`init-partial`)**:
   ```sh
   python /skills/weekly-skill/scripts/kg_builder.py init-partial --case /input/case.json --out /app/output/result.json
   ```
2. **Multi-Paper Scaffold & Full Section Reading (`scaffold` + `dump-sections`)**:
   ```sh
   python /skills/weekly-skill/scripts/kg_builder.py scaffold /input --out /app/work/scaffold.json --case-id "<case_id>"
   python /skills/weekly-skill/scripts/kg_builder.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
   ```
3. **Validation & Multi-Format Graph Export (`validate --auto-repair`)**:
   ```sh
   python /skills/weekly-skill/scripts/kg_builder.py validate \
     --scaffold /app/work/scaffold.json \
     --kg /app/work/kg.json \
     --case /input/case.json \
     --auto-repair \
     --out-md /app/output/knowledge_graph.md \
     --out-nodes-csv /app/output/kg_entities.csv \
     --out-edges-csv /app/output/kg_relations.csv \
     --report /app/output/validation_report.json
   ```
4. **Contract Projection (`compile --scaffold`)**:
   ```sh
   python /skills/weekly-skill/scripts/kg_builder.py compile \
     --scaffold /app/work/scaffold.json \
     --kg /app/work/kg.json \
     --case /input/case.json \
     --out /app/output/result.json
   ```
   `compile` maps the validated Knowledge Graph layers (`sources`/`papers`, `entities`/`nodes`, `relations`/`edges`/`triples`, `entity_alignments`/`alignments`/`conflicts`, `queries`/`graph_queries`, `evidence`/`evidence_anchors`/`provenance`, `direct_answer`/`answer`/`summary`) onto `/input/case.json`'s `output_contract` while enforcing `additionalProperties: false`.

## 3. Handling Multi-Paper Edge & Failure Modes Honestly

| Scenario | Required Action | Status / Graph State |
|---|---|---|
| Two independent papers in `primary-material.json` and `secondary-material.json` | Register distinct `source_id` (`paper-1`, `paper-2`) in `sources[]` with each paper's own `doi`, `title`, `authors`, and `source_sha256` from `corpus-manifest.json`. Never copy Paper 1 metadata to Paper 2. | `status: "success"` |
| Shared generic material/method name across Paper 1 and Paper 2 (e.g., both mention `In/CeO2` or `Transformer`) | If physical samples, synthesis parameters, datasets, or operating conditions differ, create distinct entity nodes with explicit `instance_scope` and record `decision: "distinct_homonym_or_instance"` in `entity_alignments[]`. Never synthesize their numbers into one claim. | `decision: "distinct_homonym_or_instance"` |
| JATS `paragraph_id` anchors without physical PDF pages | Keep `"page": null` in all `evidence_anchors` and cite `source_id` + `paragraph_id`. Never invent `page: 1`. | `page_basis: "unpaginated"` |
| Linearized inline formula or subscript in JSON paragraph | Cross-check `secondary-publisher.xml` via `scaffold` / `anchor` and record any formula notation clarification in `uncertainty_and_gaps`. | `status: "success"` |
| Unprovided image pixels, supplementary files, or raw clinical/experimental data | Do not infer numerical values from unprovided attachments; emit a relation with `predicate: "not_reported_for"`, `state: "not_reported"`, and record in `queries[].undetermined_or_not_reported`. | `state: "not_reported"` |
