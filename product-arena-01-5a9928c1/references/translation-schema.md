# Scientific Literature Translation — Field Dictionary, Terminology Locking & Verification Specification

This reference defines the bilingual translation schema (`glossary`, `bilingual_segments`, `quality_audit`, `uncertainty_and_gaps`) enforced by `scientific-literature-translator` (`scripts/translate_paper.py`).

## 1. Locked Terminology Table (`glossary[]` — `术语稳`)

Every recurring domain term, catalyst/material name, experimental method, quantitative metric, and technical acronym must be registered in `glossary` with a single locked `target_term`:

```json
{
  "term_id": "term-01",
  "category": "metric",
  "source_term": "space-time yield",
  "target_term": "时空产率",
  "abbreviation": "STY",
  "rejected_variants": ["空间时间收率", "空时得率"],
  "occurrence_anchors": ["p0001-b0002", "p0001-b0011", "p0002-b0003"],
  "translation_note": "Standard Chinese catalysis terminology for mass of product per mass of catalyst per hour (g_MeOH/(g_cat*h)).",
  "evidence_anchors": [
    {
      "anchor_id": "p0001-b0002",
      "page": 1,
      "section_id": "sec-00",
      "quote": "improves methanol space-time yield (STY) while suppressing reverse water-gas shift (RWGS)."
    }
  ]
}
```
- **Enforcement Rule**: `translate_paper.py validate` checks every `bilingual_segments` item whose `source_text` contains `source_term` (or `abbreviation`). If `target_text` omits `target_term` (or uses an inconsistent synonym), `validate` flags an error (or automatically replaces any declared `rejected_variants` with `target_term` when `--auto-repair` is enabled).

---

## 2. 1-to-1 Paragraph-Aligned Bilingual Segments (`bilingual_segments[]` — `段落全 & 关系准`)

Each entry in `bilingual_segments` corresponds 1-to-1 to a source anchor in `scaffold.json` in sequential reading order:

- **`segment_id`** *(string)*: Sequential ID (`seg-01`, `seg-02`, ...).
- **`anchor_id` & `paragraph_id`** *(string)*: Exact source anchor ID from `scaffold.json`.
- **`page`** *(integer or null)*: 1-based physical PDF page number for PDFs; `null` for unpaginated JATS XML/JSON, DOCX, or Markdown sources.
- **`kind`** *(string)*: `title` | `heading` | `paragraph` | `caption` | `table`.
- **`state`** *(string)*: `translated` | `partially_translated` | `unreadable` | `missing_material` | `not_reported` | `conflicting`.
- **`source_text`** *(string)*: 100% verbatim source text from the anchor.
- **`target_text`** *(string)*: Complete, terminology-locked translation.
- **`sentence_pairs`** *(array of objects)*: Sentence-by-sentence alignment (`source_sentence`, `target_sentence`) for fine-grained sentence boundary inspection.
- **`locked_terms_applied`** *(array)*: Auto-populated list of `glossary` terms verified in this segment.
- **`preserved_tokens`** *(object)*: Auto-verified `numeric_tokens`, `citation_markers`, `fig_table_eq_refs`, and `negation_cues`.
- **`translation_rationale` & `discourse_and_referent_notes`** *(string)*: Explicit explanation of pronoun referent resolution (e.g., clarifying what `"These benefits"` or `"it"` refers to), logical connectors (causal, concessive `"Although..."`, conditional `"requires...; omitting..."`), and domain phrasing.
- **`evidence_anchors`** *(array)*: Verbatim source quote and coordinates.
