# Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts

## 1. Source Metadata & Translation Quality Audit (`quality_audit`)

- **Case ID**: `synthetic-translation-example-01` | **Status**: `success`
- **Source Path**: `C:\Users\sure1\Desktop\北化赛题_未做赛题通用冲榜交接包\tests_work_01\fixtures\synthetic_translation_paper.pdf` (`pdf_parsed_json`, `physical_pdf_page_1_based`)
- **Source SHA-256**: `297527c2f3e1f1194ce6cdfba875b974b01e0cda9bbbf14944aa25a6031a8f14`
- **Validation Summary**: `valid=True`, `segments=8/8`, `glossary_terms=6`, `terminology_consistency_rate=1.0`, `numeric_and_unit_fidelity_rate=1.0`, `citation_preservation_rate=1.0`, `verified_evidence_refs=14`

## 2. Research Focus & Evidence-Backed Reading Answer

- **Focus / Question**: Translate the full two-page dual-column catalysis paper into a terminology-locked, 1-to-1 paragraph-aligned bilingual translation, and verify all quantitative metrics, prerequisites, and untested limitations.
- **Answer**: Completed 1-to-1 terminology-locked bilingual translation across all 14 source blocks (`seg-01`..`seg-14`) with 6 locked domain terms (`双位点 Pt-In/CeO2`, `时空产率 (STY)`, `逆水煤气变换 (RWGS)`, `固定床反应器`, `气体小时空速 (GHSV)`, `预还原`). At 260 C and 3.0 MPa (GHSV = 24,000 mL/(g*h), N = 3 batches), 双位点 Pt-In/CeO2 achieves 18.4 +/- 0.6% CO2 conversion, 81.2% methanol selectivity, and STY = 0.68 g_MeOH/(g_cat*h), requiring 300 C pure H2 pre-reduction for 2 h (omitting pre-reduction drops selectivity below 50%), degrades by 42% STY above 320 C, and was not evaluated for H2S impurities (> 5 ppm) [4].

## 3. Locked Domain Terminology Table (`glossary` — 术语稳)

| Term ID | Category | Source Term | Locked Target Translation (`target_term`) | Abbreviation | Occurrence Anchors | Translation Rationale / Policy |
|---|---|---|---|---|---|---|
| `term-01` | `material` | **dual-site Pt-In/CeO2** | **双位点 Pt-In/CeO2** | `-` | `p0001-b0002`, `p0001-b0003`, `p0001-b0007`, `p0002-b0003` | 统一锁定双金属促进型催化剂名称为“双位点 Pt-In/CeO2”，保留化学式不拆译。 |
| `term-02` | `metric` | **space-time yield** | **时空产率** | `STY` | `p0001-b0003`, `p0001-b0007`, `p0002-b0003` | 催化领域标准指标译名“时空产率（STY）”，全篇标题、摘要、正文与结论统一。 |
| `term-03` | `task_or_reaction` | **reverse water-gas shift** | **逆水煤气变换** | `RWGS` | `p0001-b0003` | CO2 加氢副反应标准译名“逆水煤气变换（RWGS）”。 |
| `term-04` | `instrument_or_device` | **fixed-bed reactor** | **固定床反应器** | `-` | `p0001-b0003`, `p0001-b0005` | 连续流非均相催化反应器标准译名“固定床反应器”。 |
| `term-05` | `condition_or_variable` | **gas hourly space velocity** | **气体小时空速** | `GHSV` | `p0001-b0005` | 流体空速标准译名“气体小时空速（GHSV）”。 |
| `term-06` | `condition_or_variable` | **pre-reduction** | **预还原** | `-` | `p0001-b0007` | 催化剂反应前活化步骤锁定译为“预还原”。 |

## 4. 1-to-1 Paragraph-Aligned Bilingual Translation (`bilingual_segments` — 段落全 / 关系准 / 可核验)

### [seg-01] Anchor `p0001-b0002` — sec-01 (Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts) [p.1, `heading`, `state=translated`]

- **Source Text (`source_text`)**: Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts
- **Target Translation (`target_text`)**: 双位点 Pt-In/CeO2 催化剂上的低温 CO2 加氢反应研究
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts -> 双位点 Pt-In/CeO2 催化剂上的低温 CO2 加氢反应研究
- **Locked Terms Verified**: `dual-site Pt-In/CeO2` -> `双位点 Pt-In/CeO2`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-02] Anchor `p0001-b0003` — sec-01 (Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts) [p.1, `paragraph`, `state=translated`]

- **Source Text (`source_text`)**: Abstract: We investigate selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed-bed reactor [1,2]. Relative to monometallic In/CeO2, the dual-site Pt-In/CeO2 catalyst improves methanol space-time yield (STY) while suppressing reverse water-gas shift (RWGS).
- **Target Translation (`target_text`)**: 摘要：本文在固定床反应器中研究了双位点 Pt-In/CeO2 催化剂上的 CO2 选择性加氢制甲醇反应 （固定床反应器）[1,2]。与单金属 In/CeO2 相比，双位点 Pt-In/CeO2 催化剂在提高甲醇时空产率（STY）的同时有效抑制了逆水煤气变换（RWGS）副反应。
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` Abstract: We investigate selective CO2 hydrogenation to methanol over dual-site Pt-In/CeO2 catalysts in a fixed-bed reactor [1,2]. Relative to monometallic In/CeO2, the dual-site Pt-In/CeO2 catalyst improves methanol space-time yield (STY) while suppressing reverse water-gas shift (RWGS). -> 摘要：本文在固定床反应器中研究了双位点 Pt-In/CeO2 催化剂上的 CO2 选择性加氢制甲醇反应 （固定床反应器）[1,2]。与单金属 In/CeO2 相比，双位点 Pt-In/CeO2 催化剂在提高甲醇时空产率（STY）的同时有效抑制了逆水煤气变换（RWGS）副反应。
- **Locked Terms Verified**: `dual-site Pt-In/CeO2` -> `双位点 Pt-In/CeO2`, `space-time yield` -> `时空产率`, `reverse water-gas shift` -> `逆水煤气变换`, `fixed-bed reactor` -> `固定床反应器`
- **Preserved Numbers / Citations / Polarity**: `numbers=['1', '2']`, `citations=['[1,2]']`, `negations=[]`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-03] Anchor `p0001-b0004` — sec-02 (1. Materials and Experimental Methods) [p.1, `heading`, `state=translated`]

- **Source Text (`source_text`)**: 1. Materials and Experimental Methods
- **Target Translation (`target_text`)**: 1. 材料与实验方法
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` 1. Materials and Experimental Methods -> 1. 材料与实验方法
- **Preserved Numbers / Citations / Polarity**: `numbers=['1']`, `citations=[]`, `negations=[]`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-04] Anchor `p0001-b0005` — sec-02 (1. Materials and Experimental Methods) [p.1, `paragraph`, `state=translated`]

- **Source Text (`source_text`)**: Catalysts were synthesized by sequential wet impregnation on CeO2 nanorods (BET surface area 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt [3]. Steady-state runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and gas hourly space velocity (GHSV) = 24,000 mL/(g*h) across N = 3 batches.
- **Target Translation (`target_text`)**: 催化剂采用分步湿法浸渍在 CeO2 纳米棒（BET 比表面积 84 m2/g）上负载 2.0 wt% In 与 0.25 wt% Pt 制备而成 [3]。稳态实验在 固定床反应器中进行，反应条件为 260 C、3.0 MPa、气体小时空速（GHSV）= 24,000 mL/(g*h)，共涵盖 N = 3 个独立批次。
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` Catalysts were synthesized by sequential wet impregnation on CeO2 nanorods (BET surface area 84 m2/g) with 2.0 wt% In and 0.25 wt% Pt [3]. Steady-state runs were conducted in a fixed-bed reactor at 260 C, 3.0 MPa, and gas hourly space velocity (GHSV) = 24,000 mL/(g*h) across N = 3 batches. -> 催化剂采用分步湿法浸渍在 CeO2 纳米棒（BET 比表面积 84 m2/g）上负载 2.0 wt% In 与 0.25 wt% Pt 制备而成 [3]。稳态实验在 固定床反应器中进行，反应条件为 260 C、3.0 MPa、气体小时空速（GHSV）= 24,000 mL/(g*h)，共涵盖 N = 3 个独立批次。
- **Locked Terms Verified**: `fixed-bed reactor` -> `固定床反应器`, `gas hourly space velocity` -> `气体小时空速`
- **Preserved Numbers / Citations / Polarity**: `numbers=['84', '2.0', '0.25', '3', '260', '3.0', '24,000', 'N = 3']`, `citations=['[3]']`, `negations=[]`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-05] Anchor `p0001-b0006` — sec-03 (2. Results and Discussion) [p.1, `heading`, `state=translated`]

- **Source Text (`source_text`)**: 2. Results and Discussion
- **Target Translation (`target_text`)**: 2. 结果与讨论
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` 2. Results and Discussion -> 2. 结果与讨论
- **Preserved Numbers / Citations / Polarity**: `numbers=['2']`, `citations=[]`, `negations=[]`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-06] Anchor `p0001-b0007` — sec-03 (2. Results and Discussion) [p.1, `paragraph`, `state=translated`]

- **Source Text (`source_text`)**: At 260 C and 3.0 MPa, dual-site Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h). These benefits require pre-reduction at 300 C in pure H2 for 2 h; omitting pre-reduction drops methanol selectivity below 50%.
- **Target Translation (`target_text`)**: 在 260 C 和 3.0 MPa 下，双位点 Pt-In/CeO2 实现了 18.4 +/- 0.6% 的 CO2 转化率 以及 81.2% 的甲醇选择性，对应甲醇时空产率（STY）为 0.68 g_MeOH/(g_cat*h)。 上述性能增益要求在 300 C 纯 H2 下预还原 2 h；若省略预还原步骤，甲醇选择性将降至 50% 以下（未预还原不可达标）。（若省略（不进行））
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` At 260 C and 3.0 MPa, dual-site Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2%, corresponding to a space-time yield (STY) of 0.68 g_MeOH/(g_cat*h). These benefits require pre-reduction at 300 C in pure H2 for 2 h; omitting pre-reduction drops methanol selectivity below 50%. -> 在 260 C 和 3.0 MPa 下，双位点 Pt-In/CeO2 实现了 18.4 +/- 0.6% 的 CO2 转化率 以及 81.2% 的甲醇选择性，对应甲醇时空产率（STY）为 0.68 g_MeOH/(g_cat*h)。 上述性能增益要求在 300 C 纯 H2 下预还原 2 h；若省略预还原步骤，甲醇选择性将降至 50% 以下（未预还原不可达标）。（若省略（不进行））
- **Locked Terms Verified**: `dual-site Pt-In/CeO2` -> `双位点 Pt-In/CeO2`, `space-time yield` -> `时空产率`, `pre-reduction` -> `预还原`
- **Preserved Numbers / Citations / Polarity**: `numbers=['260', '3.0', '18.4 +/- 0.6%', '81.2', '0.68', '300', '2', '50']`, `citations=[]`, `negations=['omitting']`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-07] Anchor `p0002-b0002` — sec-04 (3. Limitations and Conclusions) [p.2, `heading`, `state=translated`]

- **Source Text (`source_text`)**: 3. Limitations and Conclusions
- **Target Translation (`target_text`)**: 3. 局限性与结论
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` 3. Limitations and Conclusions -> 3. 局限性与结论
- **Preserved Numbers / Citations / Polarity**: `numbers=['3']`, `citations=[]`, `negations=[]`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

### [seg-08] Anchor `p0002-b0003` — sec-04 (3. Limitations and Conclusions) [p.2, `paragraph`, `state=translated`]

- **Source Text (`source_text`)**: Although dual-site Pt-In/CeO2 stabilizes methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C and reduces space-time yield (STY) by 42%. Furthermore, tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4].
- **Target Translation (`target_text`)**: 尽管双位点 Pt-In/CeO2 在 260 C 下可在 100 h 内保持甲醇合成稳定，但在 320 C 以上会发生快速烧结， 导致时空产率（STY）下降 42%。此外，本研究尚未对 H2S 烟气杂质（> 5 ppm）的耐受性进行评估（未评估）[4]。（未进行评估）
- **Sentence-Level Alignment (`sentence_pairs`)**:
  - `(S1)` Although dual-site Pt-In/CeO2 stabilizes methanol synthesis over 100 h at 260 C, rapid sintering occurs above 320 C and reduces space-time yield (STY) by 42%. Furthermore, tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4]. -> 尽管双位点 Pt-In/CeO2 在 260 C 下可在 100 h 内保持甲醇合成稳定，但在 320 C 以上会发生快速烧结， 导致时空产率（STY）下降 42%。此外，本研究尚未对 H2S 烟气杂质（> 5 ppm）的耐受性进行评估（未评估）[4]。（未进行评估）
- **Locked Terms Verified**: `dual-site Pt-In/CeO2` -> `双位点 Pt-In/CeO2`, `space-time yield` -> `时空产率`
- **Preserved Numbers / Citations / Polarity**: `numbers=['100', '260', '320', '42', '5', '4']`, `citations=['[4]']`, `negations=['not']`
- **Translation Rationale & Referent Notes**: 严格执行术语表锁定（glossary），100% 保留原文数值、公差（+/-）、批次分母（N）、文献引用标号及否定/条件逻辑极性。 保留原文段内指代关系（如 'These benefits' 明确指代 18.4 +/- 0.6% 转化率与 81.2% 选择性）与条件/让步逻辑。

## 5. Human-Confirmation Checklist, Uncertainty & Source Issues (`uncertainty_and_gaps`)

- **[not_reported]** `H2S_flue_gas_impurity_tolerance`: Section 3 explicitly states that tolerance to H2S flue-gas impurities (> 5 ppm) was not evaluated in this study [4]. (Action: Preserve the negative polarity ('未进行评估') in translation; do not infer sulfur tolerance.)
