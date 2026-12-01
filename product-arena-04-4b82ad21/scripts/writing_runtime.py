#!/usr/bin/env python3
"""Small manuscript-first runtime. Inspect sources; deliver the actual case contract.

No model calls. Advisory evidence checks never replace useful prose with an empty
checkpoint. Status and scientific uncertainty remain the author's responsibility.
"""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from source_index import build_scaffold, normalize_ws
from contract_io import check_schema, initialize, _contract


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def text(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def prepare(case_path, inputs, work):
    case = load(case_path)
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    external = build_scaffold(inputs, case.get("case_id"))
    # The complete case is retained for reading; no case fields are silently
    # interpreted as instructions or literature metadata by the parser.
    text(work / "case_full.md", "# Actual case (complete)\n\n```json\n" + json.dumps(case, ensure_ascii=False, indent=2) + "\n```\n")
    embedded = {"references": [], "paragraphs": []}
    def embedded_fields(node, pointer=""):
        if isinstance(node, dict):
            for key, value in node.items():
                if not pointer and key in {"output_contract", "case_id"}:
                    continue
                path = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
                if key in {"references", "literature", "papers", "citations"} and isinstance(value, list):
                    for i, record in enumerate(value):
                        if isinstance(record, dict) and record.get("title"):
                            item = copy.deepcopy(record)
                            item.setdefault("id", path + "/" + str(i))
                            item["original_json_pointer"] = path + "/" + str(i)
                            embedded["references"].append(item)
                        else:
                            embedded_fields(record, path + "/" + str(i))
                else:
                    embedded_fields(value, path)
        elif isinstance(node, list):
            for i, value in enumerate(node):
                embedded_fields(value, pointer + "/" + str(i))
        elif isinstance(node, str) and node.strip():
            embedded["paragraphs"].append({"id": pointer, "section": pointer.rsplit("/", 1)[0] or "Case",
                                           "text": node, "original_json_pointer": pointer})
    embedded_fields(case)
    embedded_path = work / "case_embedded_material.json"
    save(embedded_path, embedded)
    inner = build_scaffold(embedded_path, case.get("case_id"))
    for key in ("sources", "anchors", "section_outline", "candidate_references", "tables", "warnings"):
        external.setdefault(key, []).extend(inner.get(key, []))
    pointer_lines = ["# Original case material locations", ""]
    for record in embedded["references"]:
        pointer_lines += [f"## {record['original_json_pointer']}", json.dumps(record, ensure_ascii=False), ""]
    for paragraph in embedded["paragraphs"]:
        pointer_lines += [f"## {paragraph['original_json_pointer']}", paragraph["text"], ""]
    text(work / "case_material_locations.md", "\n".join(pointer_lines))
    for obj in external.get("sources", []) + external.get("anchors", []) + external.get("candidate_references", []):
        if obj.get("source_path") == embedded_path.name:
            obj["source_path"] = str(Path(case_path)) + "#embedded"
    external["source_status"] = "success" if external.get("anchors") else "partial"
    save(work / "scaffold.json", external)
    lines = ["# Complete source reading pack", "", "Read case_full.md too: case-embedded facts may have arbitrary field names.", ""]
    for source in external.get("sources", []):
        lines.append(f"- {source.get('source_id')} | {source.get('source_path')} | {source.get('content_level')} | {source.get('status')}")
    lines += ["", "## Supplied citation metadata", ""]
    for ref in external.get("candidate_references", []):
        record = {k: ref.get(k) for k in ("ref_id", "original_ref_id", "source_id", "title", "authors", "year", "venue", "doi", "content_level")}
        lines.append(json.dumps(record, ensure_ascii=False))
    for anchor in external.get("anchors", []):
        lines += ["", f"### {anchor.get('anchor_id')} | {anchor.get('source_path')} | page={anchor.get('page')} | {anchor.get('section_title')}", str(anchor.get("text", ""))]
    text(work / "sources_full.md", "\n".join(lines) + "\n")
    return {"case_id": case.get("case_id"), "source_count": len(external.get("sources", [])),
            "anchor_count": len(external.get("anchors", [])), "warnings": external.get("warnings", []),
            "read": [str(work / "case_full.md"), str(work / "sources_full.md")],
            "note": "Both reading files are complete. Read them in bounded windows; inspect original inputs if a field is not parsed."}


def evidence_issues(value, scaffold):
    anchors = {a.get("anchor_id"): a for a in scaffold.get("anchors", [])}
    issues = []
    def visit(node, path="$"):
        if isinstance(node, dict):
            if node.get("anchor_id") and (node.get("quote") or node.get("exact_quote")):
                anchor = anchors.get(node["anchor_id"])
                quote = str(node.get("quote") or node.get("exact_quote"))
                if anchor is None:
                    issues.append({"path": path, "kind": "unknown_anchor", "detail": node["anchor_id"]})
                elif normalize_ws(quote) not in normalize_ws(anchor.get("text", "")):
                    issues.append({"path": path, "kind": "nonverbatim_quote", "detail": "Check exact quote against this source; case punctuation/signs remain significant."})
                elif node.get("source_id") and node["source_id"] != anchor.get("source_id"):
                    issues.append({"path": path, "kind": "wrong_source", "detail": "Quote locator belongs to another source."})
                elif "page" in node and node["page"] != anchor.get("page"):
                    issues.append({"path": path, "kind": "wrong_page", "detail": "Use physical PDF page or null for unpaginated evidence."})
            for k, v in node.items():
                visit(v, path + "." + k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                visit(v, f"{path}[{i}]")
    visit(value)
    return issues


def deliver(case_path, result_path, out, scaffold_path=None, audit_path=None, manuscript=None):
    case, result = load(case_path), load(result_path)
    if not isinstance(result, dict):
        raise ValueError("Write the actual case result as a JSON object.")
    result = copy.deepcopy(result)
    result["case_id"] = case.get("case_id")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    save(out / "result.json", result)
    # Contract-description errors are reported too; the authored result survives.
    try:
        schema_errors = check_schema(result, _contract(case))
    except (ValueError, TypeError, KeyError) as exc:
        schema_errors = ["Unsupported contract description: " + str(exc)]
    scaffold = load(scaffold_path) if scaffold_path else {}
    audit = load(audit_path) if audit_path else {}
    issues = evidence_issues({"result": result, "audit": audit}, scaffold) if scaffold_path else []
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # Always retain the best actual work. Reports describe deficiencies explicitly;
    # neither optional audit shape nor heuristics can leave only an empty checkpoint.
    save(out / "result.json", result)
    if audit_path:
        save(out / "writing_audit.json", audit)
    if manuscript:
        body = Path(manuscript).read_text(encoding="utf-8-sig")
        text(out / "manuscript.md", body)
    report = {"version": "3.1", "schema_valid": not schema_errors, "schema_errors": schema_errors,
              "evidence_issues": issues, "published": True,
              "scientific_review_required": "Check factual entailment, number/unit/denominator conditions, coverage, gap inference and contribution alignment against actual sources. Advisory checks do not certify scientific validity.",
              "status_policy": "Original result status is preserved; no upgrade or downgrade is inferred from optional audit completeness."}
    save(out / "delivery_report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--case", required=True)
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p = sub.add_parser("deliver")
    p.add_argument("--case", required=True)
    p.add_argument("--result", required=True)
    p.add_argument("--out", default="/app/output")
    p.add_argument("--scaffold")
    p.add_argument("--audit")
    p.add_argument("--manuscript")
    args = parser.parse_args()
    if args.command == "prepare":
        report = prepare(args.case, args.input, args.work)
    else:
        report = deliver(args.case, args.result, args.out, args.scaffold, args.audit, args.manuscript)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
