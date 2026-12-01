# Working-draft interface, v3.0

The task's actual `output_contract` takes priority. This schema describes the internal audit, not a mandatory final-output wrapper. Keep the final result's required fields and store richer detail in companion audit files.

- `case_id`: exact original input identity.
- `status`: `success`, `partial`, `missing_material`, `unreadable`, `conflicting`, or `error`; translate only to a semantically matching contract enum. Never coerce an invalid value to the first enum member.
- `manuscript_text`: `introduction_markdown`, `related_work_markdown`. Use complete final prose, inline citations and requested language. No placeholder statements.
- `source_roles`: map each scaffold source ID to `prior_work`, `current_work`, `bibliography`, `author_notes` or a more precise documented role.
- `literature_matrix`: evidence-backed rows with problem, route, conditions, findings, reported limits, evidence level, relevance and any exclusion reason. Metadata-only records support citation identity, not findings.
- `research_background`: context, concrete bottleneck, importance grounded in supplied evidence, and `evidence_anchors`.
- `related_work_taxonomy`: group ID/name, `comparison_dimension`, `included_ref_ids`, `comparative_synthesis`, conditions and `evidence_anchors`. Group count follows the corpus; no arbitrary minimum.
- `research_gaps`: `gap_id`, `gap_statement`, `derived_from_ref_ids`, `limitation_premise`, `reasoning`, `scope`, `how_this_work_addresses`, `evidence_anchors`. Distinguish a reported limitation from a scoped author inference.
- `contributions`: `contrib_id`, `contribution_statement`, `target_gap_id`, `corresponding_method_or_section`, `corresponding_figure_table_or_metric` when a result exists, `scope_and_non_overclaim_boundary`, `evidence_anchors`. Do not invent a figure or number for a method-only contribution.
- `citation_registry`: `ref_id`, `candidate_ref_id`, `source_id`, `inline_marker`, actual `title`, `authors`, `year`, `venue_or_source`, `doi_or_url`, evidence level and `evidence_anchors`. Copy known metadata; unknown fields are null/omitted, never guessed. Candidate identity is indexed from supplied material. Preserve duplicate-title distinctions using source ID and actual DOI.
- `claim_evidence`: `claim_id`, `statement` (continuous final manuscript sentence/clause), `claim_type`, `ref_ids`, `conditions`, `evidence_anchors`; gap inferences also have `reasoning`. Types: `prior_work`, `current_work`, `gap_inference`, `author_judgment`. Factual and inferred claims require evidence. Verify semantic entailment manually after mechanical checks.
- `uncertainty_and_gaps`: missing-material, unreadable, not-reported, conflicting, unsupported-gap, unverified-contribution and format-assumption records. State consequence and author follow-up.
- `changes`: actual revision record; if drafting from scratch, say so and record substantive qualification/selection choices. Do not fabricate a before/after diff.
- `artifacts`: actual finished paths and artifact descriptions when required.
- `contract_result`: recommended direct rendering of the real case's output contract. All facts must remain consistent with the audit. Unknown aliases otherwise cause a visible compile error.

## Evidence locator

Every `evidence_anchors` item has `anchor_id`, `source_id`, `source_path`, `page`, and `quote`. Copy a contiguous exact substring from the scaffold text. The helper enriches `section_id`, original `paragraph_id`, `bbox`, and `exact_quote`. A namespaced anchor identifies one source; `source_id` is not a filename guess. Unpaginated source pages are null.

Auto-repair can restore unique source locators, whitespace wrapping, or an exact continuous span covering an ellipsis. It cannot change scientific signs, metadata, source ownership or an ambiguous short quote. Keep the same subject/condition in prose as in the evidence.

## Validation boundaries

The code checks exact quotation, locator consistency, unique registered references, supplied metadata, source ownership, numeric tokens tied to each factual claim, gap/contribution links and the actual JSON Schema. It does not prove novelty, causal meaning, statistical interpretation, cross-study comparability, prose quality or complete citation coverage. Those require the separate source-reading and editorial pass described in the playbook.
