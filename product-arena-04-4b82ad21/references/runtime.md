# Runtime and recovery — v3.0

The installed Skill root is normally `/skills/weekly-skill`. Inputs are `/input/case.json`, task instructions and nested scientific materials. Work under `/app/work`; final actual manuscript and audit artifacts belong under `/app/output`.

1. Read the actual case identity, audience/language/style/length and output contract. Run `init-partial` early. The checkpoint may be incomplete with respect to minItems/minLength; do not claim final schema success for empty evidence.
2. Run `scaffold /input` directly. It discovers supported files recursively, namespaces anchors, invokes the PDF parser for original PDFs, and indexes structured metadata separately from text. Read warnings and make source-derived metadata corrections only where actual front matter/bibliography supports them.
3. Export the entire reading pack with `dump-sections --out-md`, then read it in bounded windows. Never truncate the source pack to a top-N summary. Search is supplementary retrieval, not a substitute for reading the relevant sources.
4. Save the editable manuscript early. Build the sentence-level audit and fill `contract_result` directly when the contract uses unfamiliar fields. Read `writing-playbook.md` for scientific comparison and inference rules.
5. Run `finish --scaffold S --draft D --case C --auto-repair --out /app/output/result.json`. An invalid candidate is saved separately, with errors; it does not replace the last checkpoint. Fix the content or contract mapping and rerun. `validate` checks without publishing, `compile` publishes without companion export.

## Partial cases

- Missing full text: abstract-only claims must remain within the abstract, and bibliographic-only records cannot support a scientific finding.
- Empty library: deliver an evidence-limited outline and missing-material record. Do not invent references.
- Missing current-study results: describe the objective/proposal; leave demonstrated contributions pending.
- Conflicting sources: cite both and preserve the incompatible conditions or values.
- Unreadable PDFs: continue with other readable sources, mark the loss, and report a partial output if it affects the requested scope.
- Unknown format: choose a conventional consistent style and record the choice; obey any later explicit target style.
- Missing rendering software for requested Office/LaTeX: preserve editable source and report the absent preview. Never create a fake success record.

## Budget

64 model requests, 900 seconds, 16384 tokens per response including reasoning. Aim for 25–35 calls total. Keep source reads and file writes bounded, save useful prose by half the budget, and reserve time for source-reading review and actual contract validation. The parser shares a 180-second PDF extraction budget across the literature package. No helper calls a model endpoint or requests a secret.

## Contract semantics

`contract_io.py` uses jsonschema when installed; validation without it reports its limitations and cannot certify unsupported constraints. Remote schema references are not fetched. Unknown required fields cause errors instead of silent empty values. Dict-to-JSON-string coercion, arbitrary enum substitution and success upgrades are prohibited. The case identity comes from the original case.

`contract_result` must express the same final claims and status as the manuscript/audit. Mechanical schema validity cannot establish scientific correctness. Reopen result and manuscript after publication and inspect their consistency. Only platform-run evaluation establishes actual quality gain.
