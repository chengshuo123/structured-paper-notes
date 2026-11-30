# Scientific Translation Quality Checklist, 25-Term Cross-Disciplinary Glossary & Verification Rubric

> **Disclaimer**: All tests, exemplars, and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic fixtures (a 2-page dual-column catalysis PDF, a synthetic JATS paragraph JSON, a synthetic JATS XML article, and a synthetic DOCX document). They do **not** claim official platform fixed-case results or DeepSeek evaluation scores.

---

## 1. Self-Inspection Rubric & Translation Verification Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can use this 12-item checklist to verify a scientific translation against the four core dimensions of **阅读03｜文献翻译** (`product-arena-01-5a9928c1`):

| Dimension | Check ID | Verification Criterion | Machine Check in `translate_paper.py` | Pass Requirement |
|---|---|---|---|---|
| **术语稳** (Glossary Extraction) | `TR-CHK-01` | Domain terms, materials, methods, metrics, and abbreviations are locked in `glossary[]` with unique `source_term` and non-empty `target_term`. | `seen_source_terms` uniqueness check in `validate_translation`. | `0` duplicate or empty glossary entries. |
| **术语稳** (Full-Paper Enforcement) | `TR-CHK-02` | Every paragraph/title/abstract/caption/conclusion containing a locked `source_term` uses the exact locked `target_term` in `target_text`. | Per-segment substring check + `--auto-repair` variant harmonization. | `terminology_consistency_rate == 1.0`. |
| **段落全** (1-to-1 Alignment) | `TR-CHK-03` | Every source paragraph/heading/caption/table in scope maps 1-to-1 to a segment in `bilingual_segments[]` with exact `anchor_id` and verbatim `source_text`. | `anchor_id in anchor_index` and `verify_quote_in_anchor(source_text, anchor.text)`. | `0` omitted, merged, or unanchored paragraphs. |
| **段落全** (Sequential Order) | `TR-CHK-04` | `bilingual_segments[]` strictly follows the sequential reading order of `scaffold.anchors` across columns and pages. | `anchor_order_map` monotonic order check. | `0` out-of-order or duplicate segments. |
| **关系准** (Numeric & Denominator Fidelity) | `TR-CHK-05` | All numbers, error bars (`±`), percentages, sample sizes (`N = ...`), and `p`-values in `source_text` are preserved intact in `target_text`. | `extract_numeric_tokens` digit-by-digit verification in `validate_translation`. | `numeric_and_unit_fidelity_rate == 1.0` (`0` altered numbers). |
| **关系准** (Citation & Figure/Equation Preservation) | `TR-CHK-06` | All literature citation markers (`[1]`, `(Smith et al., 2022)`) and figure/table/equation references (`Table 1`, `Fig. 2`) in `source_text` are preserved in `target_text`. | `extract_citation_markers` & `extract_fig_table_eq_refs` check. | `citation_preservation_rate == 1.0`. |
| **关系准** (Negation & Conditional Scope) | `TR-CHK-07` | Negation cues (`not`, `without`, `omitting`, `never`) and conditional/concessive clauses (`Although`, `requires`, `only`) retain their exact logical polarity in `target_text`. | `extract_negation_cues` vs. `TARGET_NEGATION_RE` polarity check. | `0` inverted negations or dropped prerequisites. |
| **可核验** (Sentence-Level & Rationale Traceability) | `TR-CHK-08` | Segments provide `sentence_pairs`, `translation_rationale`, `discourse_and_referent_notes`, and `evidence_anchors`. | `check_evidence_list` and locator enrichment. | 100% of segments traceable to verbatim source anchors. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `scientific-literature-translator`

| Failure Mode on Scientific Literature Translation | Unassisted Baseline Agent | Agent with `scientific-literature-translator` (`parse_pdf.py` + `translate_paper.py`) |
|---|---|---|
| **Terminology drift across sections (`术语不稳`)** | Translates `"space-time yield"` as `"时空产率"` in the Abstract, `"空时收率"` in Section 3, and `"时空得率"` in Section 4. | Locks `"space-time yield" -> "时空产率"` in `glossary[]`; `validate` checks every segment and `--auto-repair` harmonizes any variant translation automatically. |
| **Paragraph skipping or summarization (`段落不全`)** | Summarizes long experimental methods or drops figure captions/table headers during multi-page translation. | `dump-sections` exports 100% untruncated anchors, and `validate` enforces 1-to-1 sequential `anchor_id` alignment. |
| **Silent numeric, citation, or negation corruption (`关系不准`)** | Drops `± 0.6%`, changes `N = 3` or `[1,2]`, or mistranslates `"was not evaluated"` into an affirmative claim. | `validate` runs deterministic regex audits on every segment for `numeric_tokens`, `citation_markers`, and `negation_cues`, rejecting any dropped number, citation, or negation. |
| **Fake PDF pages on JATS XML/JSON or DOCX (`不可核验`)** | Invents `"page": 1` on unpaginated JATS XML/JSON or Word manuscripts. | `scaffold` sets `page_basis: "unpaginated"` and `validate` enforces `"page": null`. |

---

## 3. Reusable 25-Term Cross-Disciplinary Scientific Terminology Benchmark (`25 条跨学科科研术语锁定词表`)

| # | `term_id` | Category | Source Term | Locked Target Translation (`target_term`) | Abbr. | Rejected Variants (Auto-Harmonized) |
|---:|---|---|---|---|---|---|
| 1 | `term-ex-01` | `metric` | `space-time yield` | `时空产率` | `STY` | `空时得率`, `空间时间收率` |
| 2 | `term-ex-02` | `task_or_reaction` | `reverse water-gas shift` | `逆水煤气变换` | `RWGS` | `反向水煤气位移`, `逆向水气转换` |
| 3 | `term-ex-03` | `condition_or_variable` | `gas hourly space velocity` | `气体小时空速` | `GHSV` | `气时空速`, `每小时气体空间速度` |
| 4 | `term-ex-04` | `material` | `dual-site Pt-In/CeO2` | `双位点 Pt-In/CeO2` | — | `双活性位 Pt-In/CeO2`, `双点位铂铟氧化铈` |
| 5 | `term-ex-05` | `instrument_or_device` | `fixed-bed reactor` | `固定床反应器` | — | `固定床反应釜`, `定床反应器` |
| 6 | `term-ex-06` | `method` | `sequential wet impregnation` | `分步湿法浸渍` | — | `连续湿浸渍`, `顺序湿法浸渍` |
| 7 | `term-ex-07` | `material` | `CeO2 nanorods` | `CeO2 纳米棒` | — | `氧化铈纳米杆` |
| 8 | `term-ex-08` | `metric` | `BET surface area` | `BET 比表面积` | `BET` | `BET 表面积` |
| 9 | `term-ex-09` | `condition_or_variable` | `time-on-stream` | `连续反应时间` | `TOS` | `在线运行时间`, `流上时间` |
| 10 | `term-ex-10` | `metric` | `methanol selectivity` | `甲醇选择性` | — | `木醇选择度` |
| 11 | `term-ex-11` | `metric` | `CO2 conversion` | `CO2 转化率` | — | `二氧化碳转换率` |
| 12 | `term-ex-12` | `condition_or_variable` | `pre-reduction` | `预还原` | — | `预先还原处理` |
| 13 | `term-ex-13` | `domain_concept` | `activation barrier` | `活化能垒` | — | `激活壁垒`, `活化障碍` |
| 14 | `term-ex-14` | `domain_concept` | `sintering` | `烧结` | — | `热聚结` |
| 15 | `term-ex-15` | `condition_or_variable` | `flue-gas impurities` | `烟气杂质` | — | `烟道气污染物` |
| 16 | `term-ex-16` | `method` | `density functional theory` | `密度泛函理论` | `DFT` | `密度泛函方法` |
| 17 | `term-ex-17` | `method` | `X-ray photoelectron spectroscopy` | `X 射线光电子能谱` | `XPS` | `X光电子光谱` |
| 18 | `term-ex-18` | `metric` | `turnover frequency` | `转换频率` | `TOF` | `周转频率` |
| 19 | `term-ex-19` | `metric` | `apparent activation energy` | `表观活化能` | `Ea` | `视在活化能` |
| 20 | `term-ex-20` | `method` | `randomised controlled trial` | `随机对照试验` | `RCT` | `随机控制实验` |
| 21 | `term-ex-21` | `metric` | `confidence interval` | `置信区间` | `CI` | `可信区间` |
| 22 | `term-ex-22` | `metric` | `hazard ratio` | `风险比` | `HR` | `危害比率` |
| 23 | `term-ex-23` | `method` | `ablation study` | `消融实验` | — | `剥离研究`, `消融研究` |
| 24 | `term-ex-24` | `metric` | `area under the receiver operating characteristic curve` | `受试者工作特征曲线下面积` | `AUROC` | `接收者操作特征面积` |
| 25 | `term-ex-25` | `domain_concept` | `out-of-distribution generalization` | `分布外泛化` | `OOD` | `超分布泛化` |
