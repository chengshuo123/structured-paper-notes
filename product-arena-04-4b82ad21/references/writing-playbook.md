# Writing playbook: evidence to an argument

## Read before drafting

The manuscript must help a reader understand one precise problem, the trade-offs of existing approaches, and the justified role of the present study. A source list and several gap labels do not establish that argument. Decide the central question first, then select evidence and a paragraph sequence that answers it.

## Literature matrix

Use one row per supplied work: identity; material status (full text, abstract, metadata only, secondary report); question; assumptions; technical route; data; metric and denominator; evaluation conditions; finding; reported limitation; source locator; relevance. Add an exclusion reason for supplied works outside the scope. Unknown values stay unknown. A review's description of an absent primary paper must be attributed as secondary evidence.

Choose comparison axes that answer the research question: mechanism versus operating constraint; accuracy versus labeling cost; selectivity versus stability; generalization versus training assumptions; inference versus intervention. Chronology can explain a shift but should not replace a technical comparison. Use the same axis across the works in a paragraph; expose different conditions rather than flattening them.

## Paragraph jobs

1. Establish a concrete setting and its constraint. Replace an unsupported opening about growing interest with a specific scientific need documented in the supplied materials.
2. Explain what the dominant routes achieve. Use representative supplied evidence; do not overload the introduction with every parameter.
3. Compare the unresolved trade-off. Show the difference in mechanism, assumptions or validation regime and cite each side.
4. Identify a bounded gap. State a premise, its coverage boundary, the inference and why the missing test or capability matters to this study.
5. Position the current work. Describe what was actually implemented and evaluated, followed by concise contribution sentences whose wording matches the evidence.

Use purposeful transitions: a change of assumption, a remaining constraint, or a difference in evaluation setting. Do not rely on repetitive “however”, “furthermore” or a broad importance statement to create apparent logic.

## Gap inference test

A sound gap is specific enough to be checked. For example, with wholly synthetic evidence: Study A evaluates predictor X on one site and explicitly leaves transfer untested; Study B evaluates Y on another site. These premises motivate studying transfer across the supplied settings. They do not prove that X cannot transfer, that Y is superior, or that nobody in the field has studied transfer.

Record the scope as “in the supplied studies” unless the provided corpus supports an exhaustive field-level claim. If a limitation is your inference, label it as such. If a source merely omits a detail, state “not reported” rather than attributing a negative conclusion to the authors. Explain why the current method might address the gap separately from whether an experiment demonstrates that it does.

## Contribution test

Ask what changed, where it is implemented, what evidence demonstrates it, and under which tested conditions. Map every contribution to at least one current-study method or result anchor and its target gap. Multiple contributions may address one gap; do not force a one-to-one cardinality. A method contribution need not invent a quantitative gain. A protocol draft is an objective until results exist.

A cross-study number is not a controlled baseline. Different datasets, temperatures, sample denominators, metrics or protocols prohibit an unqualified performance ranking. Preserve uncertainty and statistical meaning: a nonsignificant difference is not an improvement; correlation does not establish a mechanism; an ablation supports the tested factor under its design assumptions, not universal causation.

## Sentence audit

For each factual sentence inspect subject, predicate, polarity, scope and modality against the evidence. Bind numerical claims to their own quotes, not to an unrelated occurrence elsewhere. Keep uncertainty, units and denominator in the same comparison. Put inline citations beside the exact supported clauses. A general paragraph citation cannot justify unsupported intervening sentences.

Record a continuous manuscript span in `claim_evidence.statement`; split a mixed sentence into clauses if the claims have different sources. Use `gap_inference` plus `reasoning` for analytical synthesis, and `author_judgment` for explicitly qualified design choices. These labels do not permit invention of measurements or literature facts. Mechanical quote validation checks provenance; entailment still requires reading.

## Language and style

Use the requested language throughout. For Chinese academic prose, prefer concrete verbs and explicit conditions over abstract slogans and repeated “具有重要意义”. For English prose, favor direct subject–verb clauses and restrained claims. Define an abbreviation at first use and keep terminology consistent with the source. Translate findings faithfully; source quotes remain in their original language.

Keep the introduction and related work complementary. The introduction motivates and positions; related work develops the comparison. Avoid repeating entire comparison paragraphs in both sections. Respect word limits with a final count and editing pass. Shorten repeated background before removing an essential boundary or citation.

## Final editorial pass

Read only the manuscript, without the audit, and check whether it stands alone as a usable section. Then read only the audit, verifying that another reader can reproduce every important comparison, gap and contribution. Keep caveats about missing inputs in the audit unless they materially alter the scientific claim. Do not insert validator implementation details or competition language into the manuscript.
