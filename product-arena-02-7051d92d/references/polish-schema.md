# Academic Language Polishing — Field Dictionary, Hedge Conservation & Change-Log Specification

This reference defines the schema (`terminology_glossary`, `polished_segments`, `change_log`, `quality_audit`, `uncertainty_and_gaps`) enforced by `academic-language-polisher` (`scripts/polish_manuscript.py`).

## 1. Terminology & First-Mention Unification (`terminology_glossary[]` — `说得像`)

Every key domain term, material/catalyst formula, experimental method, and metric must be locked in `terminology_glossary`:
- `canonical_term`: The single unified academic expression used across all sections.
- `bilingual_equivalent`: Bilingual counterpart (Chinese/English) for bilingual glossaries or Chinese-to-English polishing tasks.
- `abbreviation` & `first_mention_format`: Standard acronym and its first-occurrence expansion (e.g., `"space-time yield (STY)"` at `first_mention_anchor_id`, followed by `"STY"` in subsequent paragraphs).
- `rejected_variants`: Informal, inconsistent, or drifting synonyms present in the raw draft that must be replaced by `canonical_term` (`validate --auto-repair` automatically replaces any remaining `rejected_variants` in `polished_text`).

---

## 2. Hedge, Modality & Fact Conservation (`polished_segments[]` — `没改坏`)

Each entry in `polished_segments` maps 1-to-1 to a paragraph/block in `scaffold.json` and enforces four non-negotiable conservation laws:
1. **Epistemic Hedge Conservation**: Tentative or correlational claims (`may`, `might`, `suggests`, `appears to`, `correlates with`, `partially`) must **never** be inflated into absolute or causal boosters (`undeniably proves`, `definitively demonstrates`, `completely solves`, `always eliminates`). Conversely, colloquial overclaims in the raw draft (`"very huge improvement"`, `"obviously proves"`) must be calibrated to rigorous academic register (`"substantial improvement"`, `"demonstrates"` or `"indicates"`).
2. **Numeric, Unit & Denominator Conservation**: Every number, error bar (`±`), percentage, sample size (`N = ...`), `p`-value, and unit in `original_text` must appear intact in `polished_text`.
3. **Citation & Cross-Reference Protection**: Every bracketed citation (`[1]`, `[2-4]`), author-year citation (`(Smith et al., 2022)`), LaTeX command (`\cite{...}`, `\ref{...}`), and figure/table pointer (`Fig. 1`, `Table 2`) must remain intact.
4. **Negation & Conditional Scope Conservation**: Negation cues (`not`, `without`, `omitting`, `failed to`) and conditional boundaries (`only below 300 C`, `under pure H2 pre-reduction`) must retain their exact logical scope.

---

## 3. Sentence-Level Edit Categories & Rationales (`sentence_edits[]` & `change_log[]` — `改得对 / 讲得清`)

Every modified sentence or clause records:
- `edit_id` and `anchor_id`
- `original_span` and `polished_span`
- `edit_types` (one or more from the 8 controlled categories):
  - `grammar_syntax`: Subject-verb agreement, tense/aspect consistency, article/preposition correction, dangling modifier repair.
  - `terminology_unification`: Aligning drifting terms or abbreviations to `terminology_glossary`.
  - `academic_register_tone`: Replacing colloquialisms, promotional phrasing, or inappropriate pronouns with peer-reviewed academic register.
  - `hedge_and_modality_conservation`: Preserving or calibrating epistemic hedging and causal vs. correlational precision.
  - `chinglish_de_nominalization`: Restructuring word-for-word Chinglish translations, redundant noun chains (`"make an investigation of"` -> `"investigate"`), or misplaced topic-comment structures.
  - `citation_and_symbol_protection`: Fixing spacing or syntax around citations, units, and inline formulas without altering targets.
  - `conciseness_and_flow`: Eliminating tautologies and improving inter-sentence transitions.
  - `punctuation_and_formatting`: Hyphenation of compound modifiers (`"fixed-bed reactor"`), serial commas, and unit spacing.
- `rationale`: Clear explanation enabling an independent reviewer or author to judge why the edit should be accepted.
