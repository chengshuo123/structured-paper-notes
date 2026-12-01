# Introduction and Related Work Writer v3.1

Scientific writing Skill for product-arena-04-4b82ad21. Public source: https://github.com/chengshuo123/structured-paper-notes/tree/main/product-arena-04-4b82ad21

The Agent writes coherent Introduction/Related Work prose from actual supplied literature and study records. It compares routes, derives bounded gaps, aligns contributions and retains checkable sources. The actual task's language, audience, length, citation format and output contract take priority.

## Quick use

Load SKILL.md, read the case and attachments, then write the requested manuscript and result.json directly. case.json may itself contain literature or current-study facts: read it fully.

Optional helpers:

```sh
python scripts/writing_runtime.py prepare --case /input/case.json --input /input --work /app/work
# Read case_full.md AND sources_full.md; Agent authors result and manuscript.
python scripts/writing_runtime.py deliver --case /input/case.json --result /app/output/result.json --manuscript /app/output/manuscript.md --audit /app/output/writing_audit.json --scaffold /app/work/scaffold.json --out /app/output
```

Supports nested PDF, JATS XML/JSON, DOCX, Markdown/text/LaTeX source text and BibTeX/RIS metadata. Python 3.10+; requirements.txt contains PyMuPDF and jsonschema. OCR additionally requires runtime Tesseract/language packs. No model API key is needed. Use available runtime document tools or direct reading if a helper fails.

## Architecture

- SKILL.md: concise scientific writing workflow, evidence discipline and early delivery.
- scripts/writing_runtime.py: complete case plus attachment reading pack, direct contract/evidence check, preservation of actual work.
- scripts/source_index.py and parse_pdf.py: namespaced multi-format source indexing and column-aware PDF extraction.
- scripts/contract_io.py: JSON Schema and field-description normalization. Native output is authored directly, avoiding brittle alias projection.
- scripts/write_intro_related.py: legacy advanced validator. Its private draft schema is optional and is not on the v3.1 required execution path.
- references/writing-playbook.md: comparison, gap inference, contribution and editorial checks.
- references/runtime.md and intro-related-schema.md: runtime, recovery and compact evidence audit.
- examples/: fictional interface data and illustrative outputs only; not official case answers.

## What changed after v3.0

The previous official attempt scored 53.6667, below v2.5's 62.6667; local engineering passes did not prove writing quality. v3.1 addresses reproducible design risks without asserting access to hidden execution logs:

1. Read embedded case materials as well as attachments; preserve the complete actual case in the reading pack.
2. Save populated manuscript/result early, and retain actual work even when advisory validation reports an issue.
3. Remove compulsory duplicate sentence audits and private-draft-schema publication gates from the default flow.
4. Spend the budget on coherent synthesis, full relevant literature coverage, gap premises and substantive evidence-backed contributions.
5. Normalize common field-description contract wrappers, and treat audit completeness separately from scientific run status.

These are engineering/design changes, not a promised score gain. Only the platform evaluation can establish improvement.

## Boundaries

Exact quotes do not prove entailment. Numeric equality does not prove comparable units, denominators or protocols. Missing evidence does not establish a field-wide gap. Metadata-only records cannot support findings. No software check certifies scientific novelty, causal interpretation or prose quality; the Agent performs a separate source-reading editorial review.

Chinese/English prose and common citation formats are supported. Unknown journal style uses a consistent disclosed convention. Missing results produce bounded objectives, not invented gains. Conflicts preserve both source accounts. Requested rendered Office/LaTeX outputs require actual runtime render tools.

## Reproduction

The external test_writing08_v31.py exercises embedded-case input, preservation under advisory errors, direct strict schemas, native locators, state preservation and scientific notation without heuristic false publication blocks. Synthetic examples are clearly labeled. Test workspaces, traces and formal evaluation outputs are not bundled as Skill resources. Prior-version regressions remain separate and do not imply official performance.
