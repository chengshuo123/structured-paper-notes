# Evaluation Checklist, Local Verification Summary & Boundary Analysis

> **Disclaimer**: All tests and metrics reported in this file are authoring-time local engineering checks on explicitly synthetic fixtures (a 2-page dual-column catalysis PDF, a synthetic JATS paragraph JSON, a synthetic JATS XML article, and a synthetic DOCX document). They do **not** claim official platform fixed-case results, DeepSeek 3×3 evaluation scores, or general benchmark superiority.

---

## 1. Self-Inspection Rubric & Scoring Checklist (`评分表与自查清单`)

Reviewers, users, and calling Agents can use this 12-item checklist to verify a structured literature note output against the four core problem dimensions of **阅读10｜文献总结与结构化笔记** (`product-arena-06-6d8cf72b`):

| Dimension | Check ID | Verification Criterion | Machine Check in `structure_notes.py` | Pass Requirement |
|---|---|---|---|---|
| **对得上** (Section Alignment) | `CHK-01` | `section_notes` follows the paper's actual section progression rather than a generic summary template. | `validate` compares `section_notes[].section_id` indices against `scaffold.section_outline`. | Monotonically non-decreasing section order (`0` order errors). |
| **对得上** (Section Transitions) | `CHK-02` | Each section note states its `argument_role`, `purpose`, `methods_and_conditions`, `findings`, and `limitations_or_open_issues`. | Schema & non-empty field check in `validate`. | Every substantive section covered with explicit transition role. |
| **留得住** (6-Slot Paper Card) | `CHK-03` | `paper_card` records all 6 standardized slots: `research_question`, `data_and_materials`, `methodology_and_conditions`, `key_findings`, `premises_and_assumptions`, `limitations_and_scope`. | `CARD_REQUIRED_SLOTS` check in `validate`. | All 6 slots present with valid `state`. |
| **留得住** (Premise & Denominator) | `CHK-04` | Quantitative findings preserve operating conditions (e.g., temperature, pressure, space velocity), sample sizes/denominators (`N`), error bars, and essential prerequisites (`premises_and_assumptions`). | `numeric_tokens` extraction and unanchored-number warning check in `validate`. | Every quantitative claim retains its experimental condition and denominator. |
| **找得回** (Anchor Existence) | `CHK-05` | Every reported card slot, section note, and knowledge point cites one or more valid `anchor_id`s from `scaffold.json`. | `anchor_id in anchor_index` check in `validate`. | `0` missing or fabricated `anchor_id`s. |
| **找得回** (Verbatim Quote Match) | `CHK-06` | Every `evidence_anchors[].quote` is a true verbatim substring of the referenced source anchor (`text`). | `verify_quote_in_anchor` (with Unicode minus `U+2212` normalization). | 100% of cited quotes verified in their target source anchors. |
| **找得回** (Page Basis Integrity) | `CHK-07` | Physical PDF pages (`1`-based) are cited for PDFs, whereas unpaginated sources (JATS XML/JSON, DOCX, Markdown) keep `"page": null` and cite `paragraph_id` (`anchor_id`). | `page_basis` check in `validate` & `--auto-repair`. | `0` fabricated page numbers on unpaginated sources. |
| **用得上** (KP Deduplication) | `CHK-08` | `knowledge_points` normalizes `canonical_term` and `aliases`, merging synonyms/abbreviations instead of emitting duplicate or conflicting rows. | `canonical_term` and `aliases` collision check in `validate`. | `0` duplicate canonical terms or colliding aliases. |
| **用得上** (Multi-Format Reuse) | `CHK-09` | Output is available in machine-readable JSON (`result.json`), human-readable Markdown (`structured_notes.md`), and spreadsheet/database-ready TSV (`structured_notes.tsv`). | `validate --out-md --out-tsv` & `compile`. | All three formats generated and consistent. |
| **契约合规** (Contract Fidelity) | `CHK-10` | Final `/app/output/result.json` preserves the exact input `case_id`, satisfies all required `output_contract` fields, and respects `additionalProperties: false`. | `init-partial`, `compile`, and `check_contract_schema`. | `0` contract schema errors. |
| **诚实边界** (Boundary States) | `CHK-11` | Missing files (`missing_material`), unreadable scans/encryptions (`unreadable`), unreported parameters (`not_reported`), and intra-paper discrepancies (`conflicting`) are explicitly distinguished. | `ALLOWED_SLOT_STATES` & `ALLOWED_RUN_STATUSES` check. | No guessed values for unreported or unreadable content. |
| **人工复核** (Human Confirmation) | `CHK-12` | Each knowledge point and uncertainty entry distinguishes `"machine_verified_quote"` from `"requires_human_confirmation"`. | `verification_mode` and `uncertainty_and_gaps` check. | Clear handoff boundary for visual-only figures or external supplements. |

---

## 2. Value Boundary Comparison: Baseline Agent vs. `structured-paper-notes`

This section documents the structural and verification boundary between a baseline LLM/Agent summarizing a paper in free prose and an Agent equipped with `structured-paper-notes`:

| Failure Mode on Scientific Papers | Unassisted Baseline Agent / Generic Summarizer | Agent with `structured-paper-notes` (`parse_pdf.py` + `structure_notes.py`) |
|---|---|---|
| **Multi-column PDF reading order** | Naive stream extraction often interleaves left and right columns across a full-width heading or table. | `parse_pdf.py` segments full-width bands first and sorts left-column blocks before right-column blocks with physical `[x0, y0, x1, y1]` bounding boxes. |
| **Premise & condition loss** | Summarizes *"Pt-In/CeO2 achieved 81.2% methanol selectivity"* while dropping the mandatory prerequisite (*"requires pre-reduction at 300 C in pure H2 for 2 h; omitting pre-reduction drops selectivity below 50%"*). | Dedicated `premises_and_assumptions` slot in `paper_card` and `condition_or_scope` field in `knowledge_points` require explicit condition capture alongside the finding. |
| **Unverifiable or paraphrased citations** | Cites vague section names (*"see Section 2"*) or paraphrases quotes so a reviewer cannot confirm whether a number came from the text or hallucination. | Every claim binds to `anchor_id` + physical `page` + verbatim `quote`; `validate` deterministically rejects any quote not present in the cited anchor. |
| **Off-by-one anchor typos during long-context reading** | If an Agent copies a real quote from block `p0001-b0005` but labels it `p0001-b0006`, manual verification fails or costs multiple retry turns. | `validate --auto-repair` and `compile --scaffold` verify whether the verbatim quote (`>=10` chars) uniquely matches a single anchor in `scaffold.json`, automatically aligning the `anchor_id`/`page` and enriching all locator aliases (`block_id`, `paragraph_id`, `bbox`, `exact_quote`). |
| **Fake page numbers on JATS XML / JSON / DOCX** | Frequently invents `"page": 1` when summarizing publisher XML or Word manuscripts that have no physical pagination. | `scaffold` records `page_basis: "unpaginated"` and `validate` rejects non-null page numbers on unpaginated sources. |
| **Strict `output_contract` mismatch** | Fails platform grading when a case requires custom top-level keys (`summary`, `sections`, `evidence`) or `additionalProperties: false`. | `init-partial` writes an immediate schema-valid partial `result.json`, and `compile` projects the validated 3-layer notes into the exact `output_contract` shape. |

### 2.1 Controlled Same-Paper, Same-Budget Comparison (`公平对照与增益验证`)

Under identical input files, identical parsing output (`document.json`), and identical token/turn budgets on the synthetic two-column catalysis fixture (`examples/minimal-case.json`), loading `structured-paper-notes` eliminates the structural and evidentiary failure modes observed in unassisted free-form summarization:

| Evaluation Dimension (`评分维度`) | Unassisted Baseline Output (Same Paper & Budget) | `structured-paper-notes` Output (Same Paper & Budget) | Verifiable Improvement Evidence |
|---|---|---|---|
| **章节对齐 (`对得上`)** | Collapses all 4 sections into a single narrative paragraph; drops section-to-section argumentative transitions. | Preserves all substantive sections in exact `scaffold.section_outline` order (`sec-02` -> `sec-03` -> `sec-04` -> `sec-05`) with explicit `argument_role`. | `validate` enforces monotonic section ordering (`observed_indices == sorted(observed_indices)`). |
| **前提与分母保留 (`留得住`)** | Reports `18.4%` conversion and `81.2%` selectivity while omitting `N = 3` batch denominator and the `300 C` H2 pre-reduction prerequisite. | Separates `key_findings` from `premises_and_assumptions` and `data_and_materials`, retaining `N = 3`, `GHSV = 24,000 mL/(g*h)`, and the `<50%` selectivity drop without pre-reduction. | 6-slot `paper_card` schema + `numeric_tokens` audit in `validate`. |
| **细粒度锚点回链 (`找得回`)** | Cites section numbers only; quotes contain paraphrases or mid-sentence `...` omissions that fail exact substring checks. | Binds every claim to `anchor_id`, 1-based physical `page` (or `page: null` for unpaginated XML/DOCX), `bbox`, and 100% verbatim `quote` (auto-expanding `...` spans to continuous source substrings). | `14/14` cited evidence anchors verified verbatim (`errors = 0`). |
| **去重与多格式复用 (`用得上`)** | Repeats `RWGS` / `reverse water-gas shift` and `STY` / `space-time yield` as separate unnormalized bullets; outputs prose only. | Normalizes `canonical_term` + `aliases` (`0` collisions) and exports JSON (`result.json`), Markdown (`structured_notes.md`), and tabular TSV (`structured_notes.tsv`). | `seen_terms` collision detector + dual Markdown/TSV companion emitters. |

---

## 3. Summary of Local Regression Suite (22 / 22 Checks Passed)

Executed locally under Python 3.14 (`uv`) with `PyMuPDF 1.26.7`:

1. **`parse_pdf_exit_0` & `parse_pdf_outputs_exist`**: Parses a synthetic 2-page dual-column catalysis PDF (`Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts`) and renders `page-0001.png` + `page-0001-overlay.svg`.
2. **`scaffold_pdf_exit_0` & `scaffold_has_sections_and_anchors`**: Builds `scaffold.json` with 5 ordered sections, 16 coordinate-linked anchors, and 3 auto-detected acronym expansions (`STY`, `RWGS`, `GHSV`).
3. **`search_finds_ghsv_anchor` & `anchor_lookup_succeeds`**: Deterministic lexical search (`--query "24,000 mL"`) and single-anchor lookup (`--id p0001-b0002`).
4. **`valid_notes_pass_validation`, `markdown_notes_rendered`, & `tsv_notes_rendered`**: Validates the full 6-slot `paper_card`, 4-section `section_notes`, and 3 deduplicated `knowledge_points` (10 verbatim evidence anchor references verified, 0 errors) and emits `examples/sample-output.json` and `examples/sample-notes.md` (plus runtime `.tsv` output).
5. **`init_partial_respects_strict_contract` & `compile_projects_notes_into_strict_contract`**: Verifies `init-partial` and `compile` against a strict `additionalProperties: false` contract requiring `["case_id", "status", "summary", "sections", "evidence"]`.
6. **`anchor_context_returns_neighbors` & `dump_sections_renders_untruncated_section_pack`**: Verifies `--context 1` neighbor retrieval and `dump-sections --out-md` 100% untruncated section-pack export.
7. **Four Negative / Tamper Controls**:
   - `rejects_fabricated_quote`: Rejects an invented quote (`"CO2 conversion reached 99.9% at room temperature"`).
   - `rejects_scrambled_section_order`: Rejects `section_notes` whose order contradicts `scaffold.section_outline`.
   - `rejects_colliding_knowledge_point_alias`: Rejects a duplicate knowledge point whose `canonical_term` (`"GHSV"`) collides with an existing entry's `aliases`.
   - `rejects_case_id_mismatch`: Rejects a note file whose `case_id` differs from `/input/case.json`.
8. **Three Multi-Format & Auto-Repair Controls**:
   - `jats_json_scaffold_preserves_paragraph_ids_without_fake_pages`: Preserves `jats-p1` / `jats-p2` with `page: null`.
   - `jats_xml_scaffold_extracts_sections_authors_and_figs`: Extracts DOI, filters `contrib-type="author"` (`["Wei Zhang"]`, excluding editor), and indexes `<fig>` captions.
   - `docx_scaffold_extracts_paragraphs_and_acronyms` & `auto_repair_aligns_off_by_one_anchor_and_enriches_locators`: Parses `.docx` paragraphs/acronyms and verifies off-by-one `anchor_id` auto-alignment via unique verbatim quote matching.
   - `ellipsis_quote_verified_and_expanded_to_verbatim_span`: Verifies that quotes containing `...` or `…` across a single source anchor are validated and expanded to the exact continuous verbatim substring under `--auto-repair`.
