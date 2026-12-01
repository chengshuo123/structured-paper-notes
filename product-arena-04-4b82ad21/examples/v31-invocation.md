# Synthetic v3.1 invocation

The existing literature-input.json is fictional interface data, not a real bibliography or official case. Use its R1/R2 and current-study records to exercise a normal drafting call. The actual contract is in minimal-case.json; in a real evaluation use the supplied /input/case.json instead.

1. Read the actual case and literature-input.json. The latter is standalone here; real cases may embed it under arbitrary case fields.
2. Write manuscript.md with a concrete background, comparison of validation scope/target-label requirement, supplied-corpus gap, and the actual current-study response. Retain the 40-sample, 0.25-unit and two-site boundaries; do not rank unlike studies.
3. Fill result.json directly with the actual required fields. Include bibliography and source mappings; a native locator such as literature-input.json/references/0/abstract is sufficient.
4. Save compact writing_audit.json. Use the optional deliver command below; omit scaffold if no helper index was built.

```sh
python scripts/writing_runtime.py deliver --case examples/minimal-case.json --result /app/output/result.json --manuscript /app/output/manuscript.md --audit /app/output/writing_audit.json --out /app/output
```

Illustrative manuscript text and a legacy audit representation are in sample-intro-related.md and sample-output.json. They are labeled synthetic and demonstrate source boundaries; the legacy per-sentence representation is optional in v3.1. No example is a prepared official answer.
