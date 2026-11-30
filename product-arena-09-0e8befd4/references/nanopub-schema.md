# Scientific Nanopublication — Field Dictionary, Controlled Predicates & Provenance Specification

This reference defines the Nanopublication quad structure (`nanopub_id`, `assertion`, `provenance`, `publication_info`), controlled predicate vocabulary, evidence anchor rules, and machine-vs-human verification boundaries used by `nanopub-extractor` (`scripts/nanopub_extract.py`).

## 1. Nanopublication Core Unit (`nanopublications[]`)

Each entry in `nanopublications` represents one atomic, independently falsifiable scientific assertion together with its minimal evidence provenance and source publication metadata:

```json
{
  "nanopub_id": "np-01",
  "assertion": {
    "assertion_id": "asrt-01",
    "state": "reported",
    "statement": "Dual-site Pt-In/CeO2 achieves a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2% at 260 C and 3.0 MPa.",
    "subject": "Dual-site Pt-In/CeO2 catalyst",
    "predicate": "achieves_value",
    "object": "CO2 conversion 18.4 +/- 0.6% and methanol selectivity 81.2% (STY = 0.68 g_MeOH/(g_cat*h))",
    "polarity": "positive",
    "conditions_or_scope": "Fixed-bed reactor at 260 C, 3.0 MPa, H2/CO2 = 3:1, GHSV = 24,000 mL/(g*h), N = 3 batches after 300 C H2 pre-reduction for 2 h.",
    "uncertainty_or_boundary": "Evaluated under clean H2/CO2 feed without sulfur impurities."
  },
  "provenance": {
    "support_type": "direct_evidence",
    "verification_mode": "machine_verified_quote",
    "confidence": "high",
    "confidence_rationale": "Directly stated with explicit mean +/- error bar and space-time yield in Section 3.",
    "evidence_anchors": [
      {
        "anchor_id": "p0001-b0011",
        "page": 1,
        "section_id": "sec-03",
        "quote": "At 260 C and 3.0 MPa, dual-site Pt-In/CeO2 achieved a CO2 conversion of 18.4 +/- 0.6% and methanol selectivity of 81.2%, corresponding to a methanol space-time yield (STY) of 0.68 g_MeOH/(g_cat*h)."
      }
    ]
  },
  "publication_info": {
    "title": "Low-Temperature CO2 Hydrogenation over Dual-Site Pt-In/CeO2 Catalysts",
    "authors": [],
    "year": 2026,
    "doi": null,
    "source_path": "synthetic_catalysis_paper.pdf",
    "source_sha256": "<64_hex_sha256_from_scaffold>",
    "page_basis": "physical_pdf_page_1_based",
    "version_or_stage": "published_or_supplied_source",
    "extraction_method": "nanopub-extractor/v2.5"
  }
}
```

### 1.1 Atomic Granularity Criteria (`拆得细`)
- **Single Truth Value**: Each `assertion.statement` must express one scientific claim (or one tightly coupled metric measurement under a single condition) that can be independently judged true, false, or unreported.
- **No Paragraph Dumping**: Statements longer than `360` characters or packing `>= 3` full sentences are rejected by `nanopub_extract.py validate`.
- **Distinct Subject & Object**: `subject` and `object` must be non-empty and canonically distinct (`canonical_term(subject) != canonical_term(object)`). Never confuse the treatment catalyst/intervention (`subject`) with the baseline comparator or measured response (`object`).
- **Explicit Scope & Denominators**: Always preserve sample size/denominator (`N`), temperature/pressure/time intervals, and prerequisite treatments inside `conditions_or_scope`.

### 1.2 Controlled Predicate Vocabulary (`predicate`)

Use one of the 15 normalized controlled predicates (synonyms are automatically mapped by `validate --auto-repair`):

| Controlled Predicate | Accepted Synonyms | Scientific Usage |
|---|---|---|
| `increases` | `improves`, `enhances`, `boosts`, `elevates`, `promotes`, `accelerates` | Subject increases a quantitative metric or rate. |
| `decreases` | `reduces`, `lowers`, `suppresses`, `inhibits`, `attenuates` | Subject lowers an activation barrier, side reaction, or error rate. |
| `outperforms` | `exceeds`, `surpasses` | Subject achieves a superior metric relative to an explicit baseline object. |
| `achieves_value` | `reaches`, `measures`, `has_value`, `exhibits` | Subject attains a specific quantitative value/interval under stated conditions. |
| `causes` | `induces`, `triggers`, `leads_to` | Direct mechanistic or causal relationship demonstrated in the paper. |
| `requires_condition` | `requires`, `depends_on`, `prerequisite_for` | Essential pretreatment, premise, or assumption required for a finding to hold. |
| `correlates_with` | `associated_with` | Non-causal statistical association or co-variation. |
| `stabilizes` | `maintains` | Subject maintains performance over a stated duration or regime. |
| `degrades_under` | `deactivates_under`, `sinters_above`, `fails_under` | Subject loses activity or fails beyond a boundary condition. |
| `limited_by` | `constrained_by` | Operational boundary or physical bottleneck restricting the subject. |
| `not_evaluated_for` | `untested_for`, `not_reported_for` | Parameter, impurity, or regime explicitly left untested (`state: "not_reported"`). |
| `synthesized_by` | `prepared_by` | Material preparation route, loading, or structural specification. |
| `operated_at` | `tested_at` | Reactor, instrument, or protocol operating condition. |
| `conflicts_with` | `inconsistent_with` | Discrepancy between two locations in the source material (`state: "conflicting"`). |

### 1.3 Allowed `state` & `polarity` Values
- **`assertion.state`**:
  - `reported`: Explicitly stated in the source and backed by `provenance.evidence_anchors`.
  - `not_reported`: Searched across relevant sections and explicitly not reported/evaluated by the authors.
  - `unreadable`: Located in a corrupted/scanned region without recoverable text.
  - `missing_material`: Refers to an external supplement not provided in `/input`.
  - `conflicting`: Two source anchors report inconsistent values; cite both anchors in `provenance.evidence_anchors`.
- **`assertion.polarity`**: `positive` | `negative` | `neutral` | `refuted` | `uncertain`.

---

## 2. Minimal Sufficient Evidence & Provenance (`provenance`)

- **`support_type`**:
  - `direct_evidence`: The verbatim quote directly states the assertion without multi-step extrapolation.
  - `indirect_inference`: The assertion synthesizes or compares two measurements (e.g., computing a ratio from two table rows); cite all contributing anchors.
  - `methodological_premise`: Captures an experimental prerequisite, synthesis parameter, or protocol setup.
  - `boundary_limitation`: Captures an operational failure boundary or untested scope limitation.
  - `conflicting_evidence`: Captures contradictory statements across text/tables.
- **`verification_mode`**: `"machine_verified_quote"` (verified by verbatim anchor substring) vs. `"requires_human_confirmation"` (visual figure trend reading or ambiguous OCR).
- **`confidence` & `confidence_rationale`**: `"high"` | `"medium"` | `"low"`, accompanied by a concrete rationale referencing sample size (`N`), error bars, or direct vs. inferred support.
- **`evidence_anchors`**:
  - `anchor_id` *(string, required)*: Exact identifier from `scaffold.json` (`p0001-b0011`, `p0002-t01`, `jats-p0003`, `docx-p0002`, `md-p0004`).
  - `page` *(integer or null)*: 1-based physical PDF page number for PDFs; `null` for unpaginated JATS XML/JSON, DOCX, or Markdown sources.
  - `section_id` *(string)*: Enclosing section identifier from `scaffold.section_outline`.
  - `quote` *(string, required)*: Minimal sufficient verbatim substring from the anchor's `text`.

---

## 3. Deduplicated Entity Glossary (`entity_glossary`)

`entity_glossary` normalizes key catalysts, materials, variables, reactions, and metrics so subjects and objects across Nanopublications use consistent canonical names:

```json
{
  "entity_id": "ent-01",
  "category": "material | variable | metric | reaction | condition",
  "canonical_name": "Dual-Site Pt-In/CeO2 Catalyst",
  "aliases": ["Pt-In/CeO2", "0.25 wt% Pt - 2.0 wt% In/CeO2"],
  "definition_or_role": "Primary promoted bimetallic catalyst evaluated for low-temperature CO2 hydrogenation."
}
```
No two glossary entries may share the same normalized `canonical_name` or have colliding `aliases`.
