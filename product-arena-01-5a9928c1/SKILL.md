---
name: scientific-literature-translator
description: Translate scientific papers (PDF, JATS XML/JSON, DOCX, Markdown, or LaTeX) into terminology-locked, paragraph-aligned, and fact-verified bilingual translations (JSON, Markdown, and CSV). Use this Skill whenever a user or evaluation task asks to translate a research paper or section range, enforce a unified domain terminology glossary across title/abstract/body/captions/conclusions, preserve 1-to-1 paragraph alignment across multi-column or multi-page layouts, protect numbers/units/formulas/citation markers/negation polarity, or audit translation quality with verbatim source evidence anchors.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing; optional system Tesseract 5.x for OCR. JATS XML/JSON, DOCX, and Markdown/text run on Python standard library alone without external model API keys.
---

# Terminology-Locked Scientific Literature Translator (`scientific-literature-translator` v2.5)

Deliver **terminology-locked**, **1-to-1 paragraph-aligned**, **fact/number/formula/citation-verified**, and **source-traceable** bilingual scientific translations across **JSON, Markdown, and CSV**. Never summarize or paraphrase a paper instead of translating it, never invent content from a filename or domain memory, and never silently drop or alter numeric values, units, sample sizes (`N`), statistical bounds (`p`-values, `±`), inline formulas, figure/table labels, or citation brackets (`[1]`, `(Smith et al., 2022)`).

This Skill directly resolves the four core requirements of **阅读03｜文献翻译：科研阅读：回答问题，也给出依据** (`product-arena-01-5a9928c1`):

1. **术语稳 (Enforced Terminology Consistency across Title, Abstract, Body, Captions & Conclusion)**: Domain terms and abbreviations (`glossary[]`) are extracted first and locked to a single canonical target translation (`target_term`). `translate_paper.py validate --auto-repair` deterministically checks every paragraph where a source term or abbreviation appears, ensuring 100% consistent translation across title, abstract, main sections, figure/table captions, and conclusions (and automatically backfilling/harmonizing synonymous variants when `--auto-repair` is enabled).
2. **段落全 (100% Complete, 1-to-1 Paragraph & Section Alignment)**: Every source paragraph, heading, figure caption, and table header in the requested scope (`scaffold.anchors`) maps 1-to-1 to a bilingual segment (`bilingual_segments[]`) carrying the exact `anchor_id` (`paragraph_id`), `section_id`, `page` (or `null` for unpaginated JATS/DOCX), `kind`, verbatim `source_text`, `target_text`, `sentence_pairs`, and `translation_rationale`. No paragraph is skipped, merged without trace, duplicated, or scrambled across columns/pages.
3. **关系准 (Zero-Tamper Numeric, Unit, Formula, Citation & Negation/Condition Fidelity)**: Deterministic audits verify that every number, error bar (`±`), percentage, sample denominator (`N = ...`), `p`-value, inline formula/variable, figure/table reference (`Fig. 1`, `Table 2`), citation marker (`[1]`, `[2-4]`), negation polarity (`not`, `never`, `without`, `failed to`), and conditional scope (`only when`, `above 320 C`, `under H2 pre-reduction`) in `source_text` is faithfully preserved in `target_text`.
4. **可核验 (Traceable Bilingual Evidence, Rationale & Human-Confirmation Checklist)**: Every translated segment links back to its exact source anchor and verbatim quote (`evidence_anchors`), records explicit `translation_rationale` (for complex syntax, pronoun referents, passive-to-active shifts, or domain conventions), and isolates ambiguous/unreadable/image-only formulas into `quality_audit` and `uncertainty_and_gaps` (`verification_mode: "requires_human_confirmation"`).

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, read `/input/case.json` and `/input/task.md` first, and inspect all files under `/input`. Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always resolve helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before running PDF parsing or full-document translation, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving the exact `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/translate_paper.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

### Step 1B: Distinguish the four boundary / exception states explicitly
- `missing_material`: A referenced file, supplement, or figure/table file is absent from `/input`.
- `unreadable`: Encrypted PDF, corrupted file, or blurred scan/image-only formula where OCR or visual inspection cannot recover the exact symbols.
- `not_reported`: A question asked by the task is not mentioned anywhere in the source text.
- `conflicting`: The source paper itself contains an internal typo or discrepancy between text and table (preserve the exact translation of both and note the source discrepancy in `uncertainty_and_gaps` without silently altering the author's numbers).

---

## 2. Parse the Paper & Build the Terminology-Aware Translation Scaffold

### Step 2A: If the input is a PDF, run the column-aware parser
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/paper.pdf --out /app/work/parsed --ocr auto --time-budget 180
```
- When a page contains complex two-column layouts, figures, or multi-page tables, render selective pages (`--render-pages 1,2`) to inspect visual layout and caption boundaries.

### Step 2B: Build the section outline, paragraph anchor index, and token/term inventory (`scaffold.json`)
`translate_paper.py scaffold` natively supports:
- Parsed PDF `document.json` (`page_basis: "physical_pdf_page_1_based"`)
- Publisher / JATS paragraph JSON (`.json`, e.g., `material.json`, `primary-material.json`)
- JATS / publisher XML (`.xml`, `.nxml`, `page_basis: "unpaginated"`)
- Word documents (`.docx`, `page_basis: "unpaginated"`)
- Markdown, LaTeX, or plain text (`.md`, `.txt`, `.tex`, `page_basis: "unpaginated"`)

```sh
python /skills/weekly-skill/scripts/translate_paper.py scaffold /app/work/parsed/document.json \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` automatically extracts every anchor's `numeric_tokens`, `citation_markers` (`[1]`, `(Author, Year)`), `formula_or_symbol_tokens`, `negation_and_condition_cues`, and `candidate_acronyms` so zero tokens are lost during translation.
- **Page Basis Rule**: When `scaffold.paper_metadata.page_basis` is `"unpaginated"` (JATS XML/JSON, DOCX, Markdown), keep `page: null` in every `bilingual_segments` and `evidence_anchors` entry. Never fabricate `page: 1` for unpaginated sources.

---

## 3. Export the Full Untruncated Source Pack & Author the Bilingual Translation

Export the **100% untruncated text** of all sections and anchors in original reading order into `/app/work/sections_full.md`, and use `search` / `anchor --context 1` for targeted cross-section terminology and referent checks:

```sh
python /skills/weekly-skill/scripts/translate_paper.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
python /skills/weekly-skill/scripts/translate_paper.py search /app/work/scaffold.json --query "selectivity" --limit 12
python /skills/weekly-skill/scripts/translate_paper.py anchor /app/work/scaffold.json --id p0001-b0011 --context 1
```

Following `templates/translation-template.json` and `references/translation-schema.md`, author `/app/work/translation.json` with:
1. **`question_or_focus` & `direct_answer`**: If the task asks reading comprehension questions alongside the translation, answer them directly with `[seg-XX / anchor_id]` citations and bilingual evidence.
2. **`glossary`**: Locked domain terminology table (`term_id`, `source_term`, `target_term`, `abbreviation`, `category`, `locked_policy`, `occurrence_anchors`, `translation_note`, and `evidence_anchors`). Define all recurring technical terms, materials, methods, metrics, and acronyms before or alongside paragraph translation so every occurrence across title, abstract, body, captions, and conclusion uses the exact same `target_term`.
3. **`bilingual_segments`**: Complete, ordered 1-to-1 paragraph translations covering every anchor in the requested translation scope (`segment_id`, `anchor_id`, `paragraph_id`, `section_id`, `section_title`, `page`, `kind`, `state`, verbatim `source_text`, `target_text`, `sentence_pairs`, `locked_terms_applied`, `preserved_tokens` [numbers, units, citations, formulas], `discourse_and_referent_notes`, `verification_mode`, and `evidence_anchors`).
4. **`quality_audit` & `uncertainty_and_gaps`**: Explicit self-check summary (`terminology_consistency_rate`, `paragraph_coverage_rate`, `numeric_and_unit_fidelity_rate`, `citation_and_formula_preservation_rate`) plus any ambiguous idioms, image-only formulas, or source typos requiring human confirmation.

> **Complete Translation & Zero-Tamper Rule**: Read `/app/work/sections_full.md` completely and translate every paragraph in the requested scope in exact `scaffold.anchors` order. Never replace a paragraph translation with a summary, never drop parenthetical numbers/error bars/sample denominators (`N`)/citations, and always copy `source_text` and `evidence_anchors[].quote` verbatim from `scaffold.json`.

---

## 4. Validate Terminology, Paragraph Alignment & Numbers, Then Compile to `output_contract`

### Step 4A: Run deterministic translation validation (with `--auto-repair`) and export Markdown + CSV
```sh
python /skills/weekly-skill/scripts/translate_paper.py validate \
  --scaffold /app/work/scaffold.json \
  --translation /app/work/translation.json \
  --case /input/case.json \
  --auto-repair \
  --out-md /app/output/bilingual_translation.md \
  --out-glossary-csv /app/output/glossary.csv \
  --out-segments-csv /app/output/bilingual_segments.csv \
  --report /app/output/validation_report.json
```
- `validate --auto-repair` deterministically verifies:
  - **术语稳**: Every `glossary` entry has a unique `source_term` and non-empty `target_term`; every `bilingual_segments` item where `source_term` appears in `source_text` contains the locked `target_term` (or its declared abbreviation) in `target_text` (`--auto-repair` harmonizes minor variant translations and populates `locked_terms_applied`).
  - **段落全**: `bilingual_segments` follows the exact anchor order of `scaffold.json` without duplicate or missing `anchor_id`s, and `source_text` matches the source anchor (`--auto-repair` aligns off-by-one `anchor_id`s by unique verbatim quote match and expands `"A ... B"` ellipsis spans).
  - **关系准**: Every numeric token (numbers, percentages, `±` error bars, `N = ...`, `p`-values) and citation bracket (`[1]`, `[2,3]`) in `source_text` is preserved in `target_text`, and negation cues in `source_text` have corresponding target negation markers.
  - **可核验**: Every segment and glossary term binds to valid `evidence_anchors` with `page: null` enforced for unpaginated JATS/DOCX sources.

### Step 4B: Compile validated translation into `/app/output/result.json`
```sh
python /skills/weekly-skill/scripts/translate_paper.py compile \
  --scaffold /app/work/scaffold.json \
  --translation /app/work/translation.json \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 5. Minimal Interface Example

A synthetic interface example is provided in `examples/minimal-case.json`, `templates/translation-template.json`, `examples/sample-output.json`, and `examples/sample-translation.md` (illustrative only, plus a 12-item translation verification rubric and 25-term cross-disciplinary terminology benchmark in `references/evaluation-rubric.md`).
