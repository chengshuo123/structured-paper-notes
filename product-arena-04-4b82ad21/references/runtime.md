# Runtime v3.1

Read `case.json` completely, including embedded literature/results/drafts and the exact output_contract. The mandatory outcome is usable prose and the directly authored case result, not a private audit schema.

Optional preparation:

```sh
python scripts/writing_runtime.py prepare --case /input/case.json --input /input --work /app/work
```

This produces complete case_full.md, sources_full.md and a multi-format scaffold. Read both text files in bounded windows. Plain JSON/text can also be read directly. PDF extraction shares a 180-second package budget; absent/failed extraction is explicitly reported and other material remains usable.

Write manuscript.md, result.json and a compact writing_audit.json directly under /app/output. Follow the actual required field names. Keep the four writing components and source mappings aligned; avoid redundant mandatory sentence-by-sentence JSON copies.

Optional final check:

```sh
python scripts/writing_runtime.py deliver --case /input/case.json --result /app/output/result.json --manuscript /app/output/manuscript.md --audit /app/output/writing_audit.json --scaffold /app/work/scaffold.json --out /app/output
```

The helper saves actual work before reporting schema/evidence issues. Correct reported scientific or schema errors; native page/paragraph/reference locators are accepted even without generated anchor IDs. An optional audit's shape must not suppress a valid result. No status is inferred from audit completeness. Only the author can decide honest success versus partial from the task's actual completion.

If helpers fail, deliver direct source-supported writing and disclose any real limitation. Preserve evidence fidelity: advisory checking never authorizes invented references, changed values or unsupported novelty. The old write_intro_related.py validator remains available for advanced users, but is not on the required runtime path.

Aim for 12–24 requests, persist a populated result by the first third of the 900-second budget, and reserve time for one scientific editorial pass. Write in short chunks. Source conflicts, missing input, absent reporting and unreadable files remain distinct. Office/LaTeX previews must be actually rendered when requested.
