# Review checklist and evaluation boundaries

These are quality criteria and synthetic engineering tests, not official scores or measured baseline gains. No hidden-case answers are bundled. The platform supplies its own fixed cases and control condition.

| Check | Evidence to inspect | Verification method |
|---|---|---|
| 1. Task fit | Requested language, audience, word limit and section scope | Editorial pass against actual instructions |
| 2. Concrete motivation | Problem and technical constraint appear in supplied sources | Source-reading review |
| 3. Comparative organization | Groups share a scientific comparison axis | Editorial pass; no arbitrary group quota |
| 4. Balanced comparison | Conditions, denominators, assumptions and trade-offs remain distinct | Inspect each work's actual anchors |
| 5. Scoped gap | Cited premise, inference and supplied-corpus scope are explicit | Source-reading review plus gap links |
| 6. Bounded contribution | Current-study method/result supports the contribution and boundary | Current-work anchors and gap IDs |
| 7. Citation identity | Actual title/authors/year/DOI and source ownership | Deterministic metadata checks |
| 8. Exact provenance | Continuous source quote, correct page/source/paragraph | Deterministic quote/locator checks |
| 9. Sentence support | Factual clauses have suitable claim-evidence records | Deterministic map checks plus semantic review |
| 10. Numeric fidelity | Values occur in the bound quote; units/uncertainty/denominator preserved | Numeric-token check plus semantic review |
| 11. Honest exceptions | Missing, unreadable, not reported and conflicting cases separated | Inspect audit and run status |
| 12. Usable output | Editable prose, complete requested schema, real artifact paths, no placeholders | Schema validator plus artifact inspection |

## Local verification

The v3.1 external `test_writing08_v31.py` exercises embedded case references, arbitrary author facts, direct strict schemas, native source locators, optional-audit variation, scientific notation, explicit issue reporting and preservation of actual writing. The earlier `test_product-arena-04-4b82ad21.py` tests the optional legacy strict validator; its publication gates are not the v3.1 default flow. Engineering test passes do not establish that a paragraph is convincing or a gap scientifically novel. v3.0's official 53.6667, below v2.5's 62.6667, demonstrates why local checks alone cannot substantiate improvement.

A small authoring evaluation can compare the old and new instructions on the same synthetic source packet. Record exact prompts, artifacts, criteria and measured results. Use the skill-creator review viewer for human inspection where available. Do not generalize a local sample to official platform performance, and do not invent token costs or timing unavailable from actual traces.

## Known limits

Quote existence does not prove entailment. Numeric-token equality does not prove the units or denominator are correct. A source may state an unsupported causal interpretation. Cross-study metric ranking and literature novelty require careful scientific judgment. Automated checks reduce identifiable provenance and contract errors; the independent source-reading and editorial passes remain essential.
