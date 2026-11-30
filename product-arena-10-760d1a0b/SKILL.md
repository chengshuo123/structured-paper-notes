---
name: literature-kg-builder
description: Build verifiable, multi-paper scientific Literature Knowledge Graphs (entities, directed relations, entity alignments, cross-paper merge/non-merge boundaries, and executable graph queries) from corpus manifests, JATS XML/JSON, PDFs, DOCX, or Markdown across JSON, Markdown, and CSV. Use this Skill whenever a task asks to extract scientific entities and directed relations from one or more papers, resolve aliases/abbreviations and cross-paper homonym/condition conflicts without false merging, bind every node and edge to source_id, paragraph_id, and verbatim quotes, or execute structured graph queries with subgraph evidence and undetermined-relation boundaries.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing; optional system Tesseract 5.x for OCR. Multi-paper JATS XML/JSON (corpus-manifest.json, material.json, primary-material.json, secondary-material.json), DOCX, and Markdown run on Python standard library alone without external model API keys.
---

# Evidence-Linked Scientific Literature Knowledge Graph Builder (`literature-kg-builder` v2.5)

Construct **verifiable, queryable scientific literature knowledge graphs** (`sources` + `entities` + `relations` + `entity_alignments` + `queries`) from **single or multi-paper scientific corpora** across **JSON, Markdown, and CSV**. Never invent entities from background memory, never copy Paper 1's root `doi`/`title`/`authors` onto Paper 2, and never merge physical samples, datasets, or experimental results across distinct papers merely because they share a generic method or material name.

This Skill directly addresses the four core requirements and the multi-paper input revision of **阅读15｜文献知识图谱构建：科研阅读：回答问题，也给出依据** (`product-arena-10-760d1a0b`):

1. **抽得准 (Source-Grounded Entity Extraction)**: Extract real scientific objects (`researcher`, `material`, `method`, `task`, `metric`, `dataset`, `condition`, `finding_or_conclusion`) with `entity_id`, `canonical_name`, `category`, `aliases`, `source_ids`, `discourse_role` (`author_claim` vs. `literature_citation` vs. `background_fact`), and `evidence_anchors` (`source_id`, `paragraph_id`/`anchor_id`, `page` or `null`, and verbatim `quote`).
2. **连得对 (Directed, Condition-Scoped Relation Extraction)**: Build only evidence-backed directed edges (`relation_id`, `head_entity_id`, `predicate`, `tail_entity_id`, `direction`: `"directed"`, `polarity`, `conditions_or_scope`, `evidence_strength`, `discourse_role`, `state`, and `evidence_anchors`). Never treat mere co-occurrence, literature review citations, or speculation as direct experimental evidence.
3. **对得齐 (Cross-Paper Alias Alignment & Conflict/Non-Merge Boundaries)**: Explicitly record both `merged_alias` decisions (same concept/abbreviation with verbatim merge rationale) and `distinct_homonym_or_instance` / `conflicting_across_papers` non-merge boundaries in `entity_alignments[]`. Generic shared method or material names across `primary-material.json` and `secondary-material.json` must **never** collapse distinct physical samples, model instances, cohorts, or incompatible experimental conditions into a single fabricated conclusion.
4. **查得到、回得去 (Executable Graph Queries & Verbatim Traceability)**: Provide at least **3 executed graph queries** (`queries[]`, verifiable via `kg_builder.py query`), each returning matched `subgraph_entity_ids`, `subgraph_relation_ids`, `answer_summary`, `supporting_evidence` (`source_id` + `paragraph_id` + verbatim `quote`), and explicit `undetermined_or_not_reported` boundaries.

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, inspect `/input/case.json`, `/input/task.md`, and all files in `/input` (`corpus-manifest.json`, `material.json`, `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`, or PDFs). Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always invoke helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before parsing or reasoning, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/kg_builder.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

### Step 1B: Honor Multi-Paper Provenance & Non-Fabrication Rules
- **Multi-Paper Corpus (`corpus-manifest.json` + `primary-material.json` + `secondary-material.json`)**: Keep both papers' metadata separate in `sources[]` (`source_id`, `title`, `doi`, `year`, `authors`, `source_sha256`, `license`, `page_basis`). **Never apply the root DOI, title, or authors of Paper 1 to Paper 2.**
- **Unpaginated JATS Paragraph IDs**: When the input package provides JATS paragraph IDs without physical PDF pages (`page_basis: "unpaginated"`), keep `"page": null` in every `evidence_anchors` item and cite exact `source_id` + `paragraph_id` (`anchor_id`). Never call a synthetic page `1` an original PDF page.
- **Linearized Inline Formulas & Missing Underlying Data**: Inline formulas/subscripts in JATS JSON may be linearized (cross-check `secondary-publisher.xml` if needed). Never infer unprovided pixel values, supplementary attachments, or raw clinical/experimental data; mark unreported items as `state: "not_reported"`.

---

## 2. Parse the Corpus & Build the Multi-Source Scaffold (`scaffold.json`)

### Step 2A: If `/input` contains PDF files, parse them first
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/paper.pdf --out /app/work/parsed --ocr auto --time-budget 180
```

### Step 2B: Build the unified multi-paper scaffold (`scaffold.json`)
`kg_builder.py scaffold` accepts a directory (e.g., `/input` containing `corpus-manifest.json`, `material.json`, `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`), a comma-separated list of files, or a single parsed PDF/JSON/XML/DOCX/MD file:

```sh
python /skills/weekly-skill/scripts/kg_builder.py scaffold /input \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` automatically parses `corpus-manifest.json`, links each paragraph in `primary-material.json`, `secondary-material.json`, `material.json`, and `secondary-publisher.xml` to its distinct `source_id` (e.g., `paper-1` vs. `paper-2` or exact manifest `source_id`/`doi`), extracts candidate acronyms and cross-paper shared terms (`cross_paper_term_candidates`), and records `page_basis: "unpaginated"` (`page: null`) when no physical PDF exists.

---

## 3. Read Full Untruncated Multi-Paper Sections & Author the Knowledge Graph

Export the **100% untruncated text** of all papers, sections, and paragraphs into `/app/work/sections_full.md`, and use `search` / `anchor --context 1` for targeted lookups:

```sh
python /skills/weekly-skill/scripts/kg_builder.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
python /skills/weekly-skill/scripts/kg_builder.py search /app/work/scaffold.json --query "method" --limit 15
python /skills/weekly-skill/scripts/kg_builder.py anchor /app/work/scaffold.json --id "<paragraph_id>" --context 1
```

Following `templates/kg-template.json` and `references/kg-schema.md`, author `/app/work/kg.json` with:
1. **`sources`**: Distinct source descriptors for each paper in the corpus (`source_id`, `role`: `"primary"` / `"secondary"`, `title`, `doi`, `year`, `authors`, `source_path`, `source_sha256`, `license`, `page_basis`).
2. **`entities`**: Extracted scientific nodes (`entity_id`, `canonical_name`, `category` in `researcher | material | method | task | metric | dataset | condition | finding_or_conclusion`, `aliases`, `source_ids`, `instance_scope`, `discourse_role` in `author_claim | literature_citation | background_fact`, `definition_or_role`, and `evidence_anchors` with `source_id`, `paragraph_id`, `anchor_id`, `page`, and verbatim `quote`).
3. **`relations`**: Evidence-backed directed edges (`relation_id`, `head_entity_id`, `predicate` from controlled vocabulary `uses | evaluates_on | achieves_value | outperforms | improves | decreases | causes | requires_condition | compared_with | supports | contradicts | limited_by | not_reported_for | co_occurs_without_direct_relation`, `tail_entity_id`, `direction`: `"directed"`, `polarity`, `state`, `conditions_or_scope`, `source_ids`, `discourse_role`, `evidence_strength`: `"strong_direct"` / `"moderate_contextual"` / `"weak_or_cited"` / `"conflicting"`, and `evidence_anchors`).
4. **`entity_alignments`**: Explicit cross-paper and intra-paper alignment ledger (`alignment_id`, `candidate_surface_forms`, `decision` in `merged_alias | distinct_homonym_or_instance | conflicting_across_papers | incremental_new_entity`, `target_entity_ids`, `source_ids`, `rationale`, `conflict_or_boundary_note`, and `evidence_anchors`). Always document why shared generic method/material terms across Paper 1 and Paper 2 either align at the concept level or remain distinct physical samples/datasets/experimental regimes!
5. **`queries`**: At least **3 executed graph queries** (`query_id`, `query_type`, `question`, `subgraph_entity_ids`, `subgraph_relation_ids`, `answer_summary`, `supporting_evidence`, and `undetermined_or_not_reported`).
6. **`incremental_update_log` & `uncertainty_and_gaps`**: Explicit record of how `secondary-material.json` adds nodes, merges concepts, or introduces conflicts without renumbering primary nodes, plus all `not_reported` or `conflicting` items.

---

## 4. Execute Queries, Validate Verbatim Anchors & Compile to `output_contract`

### Step 4A: Run deterministic validation (with `--auto-repair`) and export Markdown + CSV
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
- `validate --auto-repair` verifies that every entity and relation cites valid `source_id` + `paragraph_id` (`anchor_id`) from `scaffold.json`, every `quote` is a true verbatim substring of its anchor (auto-aligning off-by-one `paragraph_id`s by unique quote match and expanding `"A ... B"` ellipsis quotes), `head_entity_id` and `tail_entity_id` exist in `entities[]`, Paper 1 and Paper 2 metadata are not conflated, `entity_alignments[]` documents merge/non-merge decisions, at least 3 executable queries with valid subgraph IDs and undetermined boundaries exist, and `page: null` is enforced for unpaginated JATS sources.

### Step 4B: Run live graph queries (`query`) if additional subgraph inspection is needed
```sh
python /skills/weekly-skill/scripts/kg_builder.py query \
  --kg /app/work/kg.json \
  --entity "Pt-In/CeO2"
```

### Step 4C: Compile validated Knowledge Graph into `/app/output/result.json`
```sh
python /skills/weekly-skill/scripts/kg_builder.py compile \
  --scaffold /app/work/scaffold.json \
  --kg /app/work/kg.json \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 5. Minimal Interface Example

A synthetic multi-paper interface example (`corpus-manifest.json` + `primary-material.json` + `secondary-material.json`) is provided in `examples/minimal-case.json`, `templates/kg-template.json`, `examples/sample-output.json`, and `examples/sample-kg.md` (illustrative only, plus a 12-item quality checklist and reusable entity/relation/alignment benchmark in `references/evaluation-rubric.md`).
