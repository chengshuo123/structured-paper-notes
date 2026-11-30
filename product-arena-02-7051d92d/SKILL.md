---
name: academic-language-polisher
description: Polish scientific manuscripts (Markdown, LaTeX, DOCX, JATS XML/JSON, or PDF drafts) with terminology locking, hedge/modality conservation, zero-tamper numeric/citation/formula fidelity, and sentence-level edit logs across JSON, Markdown, and CSV. Use this Skill whenever a user or evaluation task asks to polish academic writing (journal paper, thesis, grant proposal, rebuttal, or abstract), eliminate grammatical/collocation errors or Chinglish, enforce terminology consistency across sections, preserve hedging strength and causal vs. correlational boundaries, or produce an auditable change log with before/after sentence diffs and edit rationales.
compatibility: Python 3.10+ and PyMuPDF (>=1.24,<1.27) for PDF parsing; optional system Tesseract 5.x for OCR. Markdown, LaTeX, DOCX, and JATS XML/JSON run on Python standard library alone without external model API keys.
---

# Fact-Preserving & Hedge-Conserving Academic Language Polisher (`academic-language-polisher` v2.5)

Deliver **publication-ready polished manuscripts**, **locked terminology glossaries**, **hedge- and fact-verified paragraph alignments**, and **sentence-level edit rationales (`change_log[]`)** across **JSON, Markdown, and CSV**. Never rewrite a paragraph so aggressively that hedging modifiers (`suggests`, `may`, `partially`) inflate into absolute claims (`proves`, `always`), never confuse correlation with causation, never alter numbers/units/sample sizes (`N`)/`p`-values/citation brackets (`[1]`)/LaTeX commands (`\cite{}`, `\ref{}`), and never deliver generic writing advice instead of the complete polished text + sentence-by-sentence edit explanations.

This Skill directly solves the four core requirements of **写作02｜学术语言润色：学术写作：完成产物，也保留来源** (`product-arena-02-7051d92d`):

1. **改得对 (True Grammatical, Syntactic & Collocation Correction)**: Eliminates subject-verb disagreement, tense/voice drift, article/preposition errors, dangling modifiers, run-on Chinglish sentences, and redundant nominalizations at the sentence level (`sentence_edits[]`) while preserving every informational clause.
2. **说得像 (Target Academic Register & Full-Manuscript Terminology Consistency)**: Adapts tone to the target genre (`journal_article`, `grant_proposal`, `thesis_chapter`, `peer_review_rebuttal`, or `academic_abstract`), eliminates colloquial/promotional/absolutist phrasing (`very huge`, `undeniably proves`), and enforces a locked terminology table (`terminology_glossary[]`) across introduction, methods, results, captions, and conclusions (including first-mention abbreviation standardization `"Full Name (ABBR)"`).
3. **没改坏 (Zero-Tamper Fact, Number, Citation, Negation & Hedge-Strength Conservation)**: Deterministically verifies that every numeric value, error bar (`±`), sample size (`N`), unit, citation marker (`[1]`, `\cite{}`), figure/table pointer (`Fig. 1`, `Table 2`), negation scope, conditional boundary, and epistemic hedge level (`tentative` vs. `moderate` vs. `strong` vs. `causal` vs. `correlational`) in `original_text` is conserved in `polished_text`.
4. **讲得清 (Sentence-Level Before/After Diff, Edit Category Tags & Rationales)**: Every modified sentence records `original_sentence`, `polished_sentence`, structured `edit_types` (`grammar_syntax`, `terminology_unification`, `academic_register_tone`, `hedge_and_modality_conservation`, `chinglish_de_nominalization`, `citation_and_symbol_protection`), and a clear `rationale` explaining *why* the edit improves academic quality without altering scientific meaning.

---

## 1. Inspect the Task Contract & Write an Immediate Partial Result

In the platform evaluation environment, inspect `/input/case.json`, `/input/task.md`, and all manuscript/reference files under `/input`. Use `/app/work` for intermediate files and `/app/output` for final deliverables. When installed by Harbor, this Skill lives at `/skills/weekly-skill`; always invoke helper scripts relative to this `SKILL.md` directory (`/skills/weekly-skill/scripts/...`).

### Step 1A: Immediately initialize `/app/output/result.json`
Before running manuscript parsing or polishing, run `init-partial` to create an honest, schema-compliant `/app/output/result.json` preserving `case_id` and every required `output_contract` key:

```sh
python /skills/weekly-skill/scripts/polish_manuscript.py init-partial \
  --case /input/case.json \
  --out /app/output/result.json
```

### Step 1B: Identify Target Genre, Register & Boundary States
- Inspect `/input/task.md` and `/input/case.json` for `target_genre` (`journal_article` | `grant_proposal` | `thesis_chapter` | `peer_review_rebuttal` | `academic_abstract`), target language/style (`American English`, `British English`, `Chinese Academic`, or `Bilingual`), and any user-supplied terminology constraints.
- Explicitly distinguish boundary states:
  - `missing_material`: Referenced draft file or style sheet is absent from `/input`.
  - `unreadable`: Corrupted file or unreadable scan.
  - `not_reported`: A placeholder or missing experimental parameter in the author's draft (e.g., `[TODO: add N]`); preserve the placeholder or flag it in `uncertainty_and_gaps`—never invent experimental data to fill a gap!
  - `conflicting`: The author's draft contains an internal contradiction (e.g., Abstract says `18.4%` while Results says `14.8%`, or terminology table conflicts with locked formula); preserve the text and flag the conflict in `uncertainty_and_gaps` (`verification_mode: "requires_human_confirmation"`).

---

## 2. Parse the Manuscript & Build the Deterministic Polishing Scaffold

### Step 2A: If the input draft is a PDF, run the column-aware parser first
```sh
python /skills/weekly-skill/scripts/parse_pdf.py /input/draft.pdf --out /app/work/parsed --ocr auto --time-budget 180
```

### Step 2B: Build the paragraph/sentence index and linguistic audit cues (`scaffold.json`)
`polish_manuscript.py scaffold` natively accepts Markdown/LaTeX/plain text (`.md`, `.tex`, `.txt`), Word manuscripts (`.docx`), JATS XML/JSON (`.xml`, `.json`), or parsed PDF `document.json`:

```sh
python /skills/weekly-skill/scripts/polish_manuscript.py scaffold /input/manuscript.md \
  --out /app/work/scaffold.json --case-id "<actual_case_id>"
```
- `scaffold` indexes every paragraph (`anchor_id`) and splits it into sentences, automatically extracting `numeric_tokens`, `citation_markers` (`[1]`, `\cite{...}`, `(Author, Year)`), `latex_and_formula_tokens`, `fig_table_eq_refs`, `hedge_and_modality_cues` (`may`, `suggests`, `correlates with`), `colloquial_or_overclaim_flags` (`prove`, `obviously`, `very big`, `undeniably`), and `candidate_acronyms`.
- **Page Basis Rule**: For unpaginated manuscript sources (Markdown, LaTeX, DOCX, JATS XML/JSON), `page_basis` is `"unpaginated"` and `page` must remain `null`. Never fabricate `page: 1` for unpaginated drafts.

---

## 3. Read Full Untruncated Manuscript & Author the Polished Manuscript + Edit Log

Export the **100% untruncated text** of all sections and paragraphs with linguistic audit flags into `/app/work/sections_full.md`:

```sh
python /skills/weekly-skill/scripts/polish_manuscript.py dump-sections /app/work/scaffold.json --out-md /app/work/sections_full.md
python /skills/weekly-skill/scripts/polish_manuscript.py search /app/work/scaffold.json --query "catalyst" --limit 12
python /skills/weekly-skill/scripts/polish_manuscript.py anchor /app/work/scaffold.json --id md-p0002 --context 1
```

Following `templates/polish-template.json` and `references/polish-schema.md`, author `/app/work/polished.json` with:
1. **`target_genre_and_style`**: Declared target genre, voice/tense policy, and minimal-edit principle summary.
2. **`polished_full_text`**: The complete, ready-to-use polished manuscript text assembled in exact section/paragraph order.
3. **`terminology_glossary`**: Locked domain terms (`term_id`, `canonical_term`, `bilingual_equivalent`, `abbreviation`, `first_mention_format`, `first_mention_anchor_id`, `rejected_variants`, `occurrence_anchors`, `policy_note`, and `evidence_anchors`).
4. **`polished_segments`**: 1-to-1 paragraph-aligned records (`segment_id`, `anchor_id`, `paragraph_id`, `section_id`, `section_title`, `page`, `kind`, `state`, verbatim `original_text`, `polished_text`, `hedge_and_claim_conservation`, `sentence_edits`, and `evidence_anchors`).
5. **`change_log`**: Flat, review-ready list of every sentence/phrase modification (`edit_id`, `anchor_id`, `original_span`, `polished_span`, `edit_types`, `rationale`, `meaning_and_hedge_preserved`: `true`, `verification_mode`).
6. **`quality_audit` & `uncertainty_and_gaps`**: Deterministic audit metrics (`terminology_consistency_rate`, `numeric_and_unit_conservation_rate`, `citation_and_ref_conservation_rate`, `hedge_and_polarity_conservation_rate`) plus items requiring author confirmation.

---

## 4. Validate Fact/Hedge Conservation & Compile to Exact `output_contract`

### Step 4A: Run deterministic validation (with `--auto-repair`) and export Markdown + CSVs
```sh
python /skills/weekly-skill/scripts/polish_manuscript.py validate \
  --scaffold /app/work/scaffold.json \
  --polished /app/work/polished.json \
  --case /input/case.json \
  --auto-repair \
  --out-md /app/output/polished_manuscript.md \
  --out-changes-csv /app/output/change_log.csv \
  --out-glossary-csv /app/output/terminology_glossary.csv \
  --report /app/output/validation_report.json
```
- `validate --auto-repair` deterministically verifies:
  - **改得对 & 说得像**: Every locked term in `terminology_glossary` is used consistently across all `polished_segments` (auto-replacing any remaining `rejected_variants`), and colloquial/overclaim boosters (`undeniably proves`, `very huge`) are eliminated unless quoted verbatim from an external source.
  - **没改坏**: Every number, error bar (`±`), sample size (`N`), unit, citation marker (`[1]`, `\cite{}`), figure/table reference, negation polarity, and epistemic hedge level (`may`/`suggests`/`correlates with` not inflated into `proves`/`causes`) in `original_text` is conserved in `polished_text`.
  - **讲得清**: Every modified segment has non-empty `sentence_edits` / `change_log` entries with valid `edit_types`, `original_span`, `polished_span`, and `rationale`, and every `evidence_anchors[].quote` matches the source scaffold verbatim.

### Step 4B: Compile validated polished manuscript into `/app/output/result.json`
```sh
python /skills/weekly-skill/scripts/polish_manuscript.py compile \
  --scaffold /app/work/scaffold.json \
  --polished /app/work/polished.json \
  --case /input/case.json \
  --out /app/output/result.json
```

---

## 5. Minimal Interface Example

A synthetic interface example is provided in `examples/minimal-case.json`, `templates/polish-template.json`, `examples/sample-output.json`, and `examples/sample-polished.md` (illustrative only, plus a 12-item academic polishing rubric and 20-sentence academic edit benchmark in `references/evaluation-rubric.md`).
