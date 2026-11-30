---
name: intro-related-work-writer
description: Write source-grounded, citation-verified academic Introductions and Related Work sections (JSON, Markdown, and CSV) from supplied literature packages, manuscripts, experimental notes, JATS XML/JSON, PDFs, or DOCX. Use this Skill whenever a user or evaluation task asks to draft or audit an Introduction and Related Work section, organize prior literature into comparative technical-route groups rather than chronological summary concatenation, derive concrete research gaps from cited limitations, map paper contributions 1-to-1 to actual methods/figures/tables/results without overclaiming, or verify citation metadata and claim-to-source anchors with zero fabricated references.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing; optional system Tesseract 5.x for OCR. Multi-file literature packages (JSON, JATS XML, BibTeX/RIS, DOCX, Markdown, LaTeX) run on Python standard library alone without external model API keys.
---

# Source-Grounded Introduction & Related Work Writer (`intro-related-work-writer` v2.5)

Author **publication-ready Introduction and Related Work sections** (`manuscript_text` + `research_background` + `related_work_taxonomy` + `research_gaps` + `contributions` + `citation_registry`) where **every cited paper comes strictly from the supplied input materials**, **every claim about prior work binds to a verbatim source quote**, **every research gap is derived from explicit limitations of cited works**, and **every contribution maps 1-to-1 to the current paper's actual method/figure/table/experiment evidence**. Never invent external references, DOIs, author names, years, or baseline metrics from domain memory.

This Skill directly solves the four core requirements of **写作08｜引言与相关工作写作：学术写作：完成产物，也保留来源** (`product-arena-04-4b82ad21`):

1. **立得住 (Concrete, Bottleneck-Driven Research Background)**: `research_background` anchors the domain context in concrete technical bottlenecks, operational constraints, and unsolved scientific challenges backed by supplied source anchors (`evidence_anchors`), eliminating hollow boilerplate (*"has attracted widespread attention in recent years"*).
2. **分得清 (Taxonomy-Grouped Comparative Related Work)**: `related_work_taxonomy[]` organizes cited literature by technical route, problem formulation, or evaluation paradigm (`group_id`, `route_name`, `comparison_dimension`, `included_ref_ids`, `comparative_synthesis`, `shared_strengths`, `shared_limitations`, `paper_entries[]`). Each cited work records its exact method, applicable conditions/scope, and empirical boundary—never a chronological concatenation of isolated abstracts.
3. **说得实 (Evidence-Derived Research Gaps & Explicit Judgment Boundaries)**: `research_gaps[]` derives each gap (`gap_id`, `gap_statement`, `derived_from_ref_ids`, `limitation_premise`, `how_this_work_addresses`, `claim_type`: `"evidence_derived_fact"` vs. `"author_analytical_judgment"`, `evidence_anchors`) directly from the documented limitations or conflicting conclusions of cited works.
4. **对得上 (1-to-1 Contribution-to-Result Mapping & Closed-World Citation Verification)**: `contributions[]` maps every claimed contribution (`contrib_id`, `contribution_statement`, `target_gap_id`, `corresponding_method_or_section`, `corresponding_figure_table_or_metric`, `scope_and_non_overclaim_boundary`, `evidence_anchors`) to the paper's actual methods, tables, figures, and experimental numbers, while `citation_registry[]` enforces a strict closed-world citation whitelist (`0` fabricated references).

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, inspect `/input/case.json`, `/input/task.md`, and all files under `/input`. Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always invoke helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before parsing PDFs or literature packages, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/write_intro_related.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

### Step 1B: Honor Closed-World Citation & Boundary States
- **Closed-World Reference Whitelist**: Only cite papers, preprints, or reference entries explicitly present in `/input` (`citation_registry[]`). If a domain milestone is not provided in `/input`, do **not** invent a citation for it; record the missing coverage in `uncertainty_and_gaps` (`kind: "missing_material"` or `"not_reported"`).
- **Unpaginated Sources**: When input materials are JATS XML/JSON, DOCX, BibTeX, or Markdown without physical PDF pages (`page_basis: "unpaginated"`), keep `"page": null` in every `evidence_anchors` entry and cite `source_id` + `anchor_id` (`paragraph_id`).

---

## 2. Parse the Input Literature Package & Build the Unified Scaffold (`scaffold.json`)

### Step 2A: If `/input` contains PDF files, parse them first
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/paper.pdf --out /app/work/parsed --ocr auto --time-budget 180
```

### Step 2B: Build the multi-source literature & manuscript scaffold (`scaffold.json`)
`write_intro_related.py scaffold` accepts a directory (`/input`), a comma-separated list of files, or a single JSON/XML/DOCX/MD/PDF-parsed file:

```sh
python /skills/weekly-skill/scripts/write_intro_related.py scaffold /input \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` automatically indexes all supplied source documents (`sources[]`), extracts candidate reference metadata (`candidate_references[]`: `ref_id`, `title`, `authors`, `year`, `venue_or_doi`, `source_id`), indexes every paragraph/table/figure anchor (`anchors[]`), and extracts `numeric_tokens` and `candidate_acronyms`.

---

## 3. Read Full Untruncated Sources & Author the Structured Introduction & Related Work

Export the **100% untruncated text** of all supplied sources and anchors into `/app/work/sections_full.md`, and use `search` / `anchor --context 1` for targeted evidence retrieval:

```sh
python /skills/weekly-skill/scripts/write_intro_related.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
python /skills/weekly-skill/scripts/write_intro_related.py search /app/work/scaffold.json --query "limitation" --limit 15
python /skills/weekly-skill/scripts/write_intro_related.py anchor /app/work/scaffold.json --id "<anchor_id>" --context 1
```

Following `templates/intro-related-template.json` and `references/intro-related-schema.md`, author `/app/work/intro_related.json` with:
1. **`manuscript_text`**: Complete, cohesive, publication-ready prose containing:
   - `introduction_markdown`: Integrated Introduction narrative covering Research Background -> Related Work Summary -> Research Gaps -> Contributions with inline citations (`[ref-01]`, `(Author et al., Year)`).
   - `related_work_markdown`: Detailed Related Work section organized by technical route subsections (`2.1 ...`, `2.2 ...`) with comparative trade-off analysis and gap synthesis.
   - `combined_full_text`: Complete merged text ready for direct insertion into the paper.
2. **`research_background`** (`立得住`): `domain_context`, `concrete_technical_bottleneck`, `why_timely_and_important`, `avoided_boilerplate_check`: `true`, and `evidence_anchors`.
3. **`related_work_taxonomy`** (`分得清`): At least 2 comparative technical-route groups (`group_id`, `route_name`, `comparison_dimension`, `included_ref_ids`, `comparative_synthesis`, `shared_strengths`, `shared_limitations`, `paper_entries[]`, `evidence_anchors`).
4. **`research_gaps`** (`说得实`): Concrete gaps (`gap_id`, `gap_statement`, `derived_from_ref_ids`, `limitation_premise`, `how_this_work_addresses`, `claim_type`, `evidence_anchors`).
5. **`contributions`** (`对得上`): Verifiable contribution items (`contrib_id`, `contribution_statement`, `target_gap_id`, `corresponding_method_or_section`, `corresponding_figure_table_or_metric`, `scope_and_non_overclaim_boundary`, `evidence_anchors`).
6. **`citation_registry`**: Verified closed-world bibliography (`ref_id`, `citation_key`, `title`, `authors`, `year`, `venue_or_source`, `doi_or_url`, `cited_in_sections`, `core_finding_and_condition`, `documented_limitation`, `evidence_anchors`).

---

## 4. Validate Closed-World Citations, Gaps & Contributions, Then Compile to `output_contract`

### Step 4A: Run deterministic validation (with `--auto-repair`) and export Markdown + CSVs
```sh
python /skills/weekly-skill/scripts/write_intro_related.py validate \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/intro_related.json \
  --case /input/case.json \
  --auto-repair \
  --out-md /app/output/introduction_and_related_work.md \
  --out-citations-csv /app/output/citation_coverage.csv \
  --out-taxonomy-csv /app/output/related_work_taxonomy.csv \
  --report /app/output/validation_report.json
```
- `validate --auto-repair` deterministically verifies:
  - **立得住**: `research_background` contains concrete bottleneck statements backed by verbatim `evidence_anchors` and is free of unsupported generic fluff.
  - **分得清**: `related_work_taxonomy` groups cited references by technical route with explicit comparison dimensions, conditions, and limitations, and every `ref_id` exists in `citation_registry`.
  - **说得实**: Every `research_gaps` entry links to valid `derived_from_ref_ids` in `citation_registry` and verbatim `evidence_anchors`.
  - **对得上**: Every `contributions` entry links to a valid `target_gap_id`, specifies `corresponding_method_or_section` and `corresponding_figure_table_or_metric`, preserves exact numeric findings from the source anchors, and every `citation_registry` entry is grounded in the supplied input materials (`0` hallucinated references).

### Step 4B: Compile validated Introduction & Related Work into `/app/output/result.json`
```sh
python /skills/weekly-skill/scripts/write_intro_related.py compile \
  --scaffold /app/work/scaffold.json \
  --draft /app/work/intro_related.json \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 5. Minimal Interface Example

A synthetic interface example is provided in `examples/minimal-case.json`, `templates/intro-related-template.json`, `examples/sample-output.json`, and `examples/sample-intro-related.md` (illustrative only, plus a 12-item quality checklist and comparative taxonomy benchmark in `references/evaluation-rubric.md`).
