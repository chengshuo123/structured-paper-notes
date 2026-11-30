# Academic Language Polishing Quality Checklist, Style Rules & 20-Sentence Benchmark

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic manuscript fixtures. They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Polishing Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can use this 12-item checklist to verify an academic polishing output against the four core dimensions of **写作02｜学术语言润色** (`product-arena-02-7051d92d`):

| Dimension | Check ID | Verification Criterion | Machine Check in `polish_manuscript.py` | Pass Requirement |
|---|---|---|---|---|
| **改得对** (Grammar & Syntax) | `POL-CHK-01` | Subject-verb agreement, tense consistency, article/preposition errors, and dangling modifiers are corrected without losing information. | `sentence_edits` verification & non-empty `polished_text`. | `0` unaddressed grammatical errors in polished output. |
| **改得对** (Chinglish & Nominalization) | `POL-CHK-02` | Word-for-word Chinglish constructions (`"make a deep research on"`, `"has a very big improvement"`) are restructured into idiomatic academic prose. | `OVERCLAIM_OR_COLLOQUIAL_RE` check on `polished_text`. | `0` colloquial or Chinglish phrases remaining. |
| **说得像** (Terminology Unification) | `POL-CHK-03` | `terminology_glossary[]` locks a single `canonical_term` and first-mention abbreviation format across all sections, replacing drifting variants (`rejected_variants`). | `rejected_variants` scan + `--auto-repair` harmonization. | `terminology_consistency_rate == 1.0`. |
| **说得像** (Genre & Register Fit) | `POL-CHK-04` | Tone matches the target genre (`journal_article`, `grant_proposal`, `rebuttal`, `abstract`) without promotional or absolutist hyperbole. | `target_genre_and_style` & `UNWARRANTED_BOOSTER_RE` check. | 100% academic register compliance. |
| **没改坏** (Hedge & Modality Conservation) | `POL-CHK-05` | Epistemic hedging (`may`, `suggests`, `partially`, `correlates with`) is strictly conserved and never inflated into unwarranted causal/absolute claims (`undeniably proves`). | `extract_hedge_cues` vs. `UNWARRANTED_BOOSTER_RE` check. | `hedge_and_polarity_conservation_rate == 1.0`. |
| **没改坏** (Numeric, Unit & Citation Fidelity) | `POL-CHK-06` | All numbers, error bars (`±`), sample sizes (`N`), units, citation markers (`[1]`, `\cite{}`), and figure/table pointers (`Fig. 1`, `Table 2`) are 100% conserved. | `extract_numeric_tokens` & `extract_citation_markers` check. | `numeric_and_unit_conservation_rate == 1.0` & `citation_and_ref_conservation_rate == 1.0`. |
| **没改坏** (Negation & Conditional Scope) | `POL-CHK-07` | Negation cues (`not`, `without`, `omitting`) and conditional boundaries retain their exact polarity. | `extract_negation_cues` vs. `TARGET_NEGATION_RE` check. | `0` dropped negations or conditions. |
| **讲得清** (Auditable Change Log) | `POL-CHK-08` | Every modified sentence provides `original_span`, `polished_span`, controlled `edit_types`, and a clear `rationale` in `sentence_edits` / `change_log`. | `change_log` completeness check and CSV export. | 100% of modifications accompanied by type tags and rationales. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `academic-language-polisher`

| Failure Mode on Scientific Manuscripts | Unassisted Baseline Agent | Agent with `academic-language-polisher` (`polish_manuscript.py`) |
|---|---|---|
| **Hedge erasure / claim inflation (`改坏原意`)** | Rewrites *"This trend suggests that Pt may partially suppress RWGS"* into *"This proves that Pt completely eliminates RWGS"*. | `scaffold` flags `hedge_cues`, and `validate` rejects any `polished_text` that introduces unwarranted boosters (`undeniably proves`, `completely eliminates`). |
| **Cross-section terminology drift (`说不像`)** | Leaves `"dual-site Pt-In/CeO2"` in Section 1, `"double-point Pt-In/CeO2"` in Section 2, and `"twin-site catalyst"` in Section 3. | Locks `"dual-site Pt-In/CeO2"` in `terminology_glossary[]` with `rejected_variants`, verifying and auto-harmonizing across every paragraph. |
| **Silent numeric or citation drop (`没改坏` failure)** | Drops `(N = 3)` or `[1,2]` while smoothing sentence flow. | Deterministic digit and citation audit rejects any paragraph that drops a numeric token or citation marker. |
| **Opaque whole-paragraph rewrite (`讲不清`)** | Outputs only a rewritten block with no sentence-level diff or explanation of why changes were made. | Emits both `polished_full_text` and structured `sentence_edits` / `change_log.csv` with `original_span`, `polished_span`, `edit_types`, and `rationale`. |

---

## 3. Reusable 20-Item Academic Polishing Benchmark (`20 条典型学术润色与边界守恒样例集`)

| # | Defect Type | Raw Manuscript Sentence (`original_span`) | Polished Academic Sentence (`polished_span`) | Conserved Hedge / Number / Citation |
|---:|---|---|---|---|
| 1 | `grammar_syntax` | `The dual-site catalyst were synthesized by wet impregnation [1].` | `The dual-site catalyst was synthesized via sequential wet impregnation [1].` | `[1]` |
| 2 | `chinglish_de_nominalization` | `We made a deep investigation on the selective hydrogenation of CO2.` | `We investigated the selective hydrogenation of CO2 to methanol.` | `CO2` |
| 3 | `terminology_unification` | `The double-point Pt-In/CeO2 shows high space time yield (STY).` | `The dual-site Pt-In/CeO2 catalyst exhibits a high space-time yield (STY).` | `Pt-In/CeO2`, `STY` |
| 4 | `academic_register_tone` | `At 260 C, the catalyst gets a very huge CO2 conversion of 18.4 +/- 0.6%.` | `At 260 C, the catalyst achieves a substantial CO2 conversion of 18.4 +/- 0.6%.` | `260 C`, `18.4 +/- 0.6%` |
| 5 | `hedge_and_modality_conservation` | `In-situ DRIFTS results suggest that atomic Pt may lower the H2 dissociation barrier.` | `In situ DRIFTS results suggest that atomic Pt promotion may lower the H2 dissociation barrier.` | `suggest`, `may` (tentative modality conserved) |
| 6 | `hedge_and_modality_conservation` | `Oxygen vacancy concentration correlates with methanol selectivity (r = 0.89, p < 0.01).` | `Oxygen vacancy concentration correlates positively with methanol selectivity (r = 0.89, p < 0.01).` | `correlates` (not inflated to `causes`), `r = 0.89`, `p < 0.01` |
| 7 | `citation_and_symbol_protection` | `As shown in Fig. 2a and \cite{smith2022}, selectivity reached 81.2% across N = 3 batches.` | `As illustrated in Fig. 2a and reported previously \cite{smith2022}, methanol selectivity reached 81.2% across N = 3 independent batches.` | `Fig. 2a`, `\cite{smith2022}`, `81.2%`, `N = 3` |
| 8 | `grammar_syntax` | `Having pre-reduced at 300 C for 2 h, the reactor was cooled to 260 C.` (Dangling modifier) | `After the catalyst was pre-reduced at 300 C in pure H2 for 2 h, the reactor was cooled to 260 C.` | `300 C`, `2 h`, `260 C` |
| 9 | `conciseness_and_flow` | `It is worth noting that omitting pre-reduction makes selectivity drop below 50%.` | `Notably, omitting the pre-reduction step reduces methanol selectivity to below 50%.` | `omitting` (negation), `50%` |
| 10 | `punctuation_and_formatting` | `Steady state kinetic runs were conducted in a fixed bed reactor at 3.0 MPa.` | `Steady-state kinetic runs were conducted in a fixed-bed reactor at 3.0 MPa.` | `3.0 MPa` |
| 11 | `academic_register_tone` | `This result obviously and undeniably proves our catalyst is the best.` | `These results demonstrate the superior catalytic performance of dual-site Pt-In/CeO2 under the tested conditions.` | Calibrated overclaim to bounded empirical claim |
| 12 | `terminology_unification` | `Reverse water gas shift (RWGS) side reaction was suppressed.` | `The reverse water-gas shift (RWGS) side reaction was effectively suppressed.` | `RWGS` |
| 13 | `chinglish_de_nominalization` | `There are 3 batches of samples were tested under GHSV = 24,000 mL/(g*h).` | `Three independent catalyst batches (N = 3) were evaluated at a gas hourly space velocity (GHSV) of 24,000 mL/(g*h).` | `3`, `24,000 mL/(g*h)` |
| 14 | `hedge_and_modality_conservation` | `Above 320 C, InOx migration appears to partially encapsulate Pt sites, reducing STY by 42%.` | `Above 320 C, InOx migration appears to partially encapsulate the Pt sites, thereby reducing the STY by 42%.` | `320 C`, `appears to`, `partially`, `42%` |
| 15 | `citation_and_symbol_protection` | `Tolerance to H2S (> 5 ppm) was not evaluated in this study [4].` | `Tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4].` | `> 5 ppm`, `not` (negation), `[4]` |
| 16 | `grammar_syntax` | `Compare with baseline In/CeO2 (STY = 0.27 g/(g*h)), Pt-In/CeO2 reaches 0.68 g/(g*h).` | `Compared with the baseline In/CeO2 catalyst (STY = 0.27 g/(g*h)), dual-site Pt-In/CeO2 achieves an STY of 0.68 g/(g*h).` | `0.27`, `0.68` |
| 17 | `academic_register_tone` | `In our grant proposal, we will try our best to solve sulfur poisoning.` | `Future work will systematically investigate sulfur-poisoning resistance under simulated flue-gas feeds.` | Grant/future work register |
| 18 | `conciseness_and_flow` | `We thank Reviewer 2 for pointing out this mistake, and we have added Table 2.` | `We thank the Reviewer for this insightful comment; we have incorporated the requested comparison in Table 2.` | `Table 2` (rebuttal register) |
| 19 | `terminology_unification` | `The CeO2 nano-rods support has a BET area of 84 m2/g.` | `The CeO2 nanorod support exhibits a BET specific surface area of 84 m2/g.` | `84 m2/g` |
| 20 | `hedge_and_modality_conservation` | `This preliminary cohort (N = 28) indicates a potential reduction in error rate (p = 0.042).` | `This preliminary cohort (N = 28) indicates a potential reduction in the classification error rate (p = 0.042).` | `preliminary`, `N = 28`, `indicates`, `potential`, `p = 0.042` |
