#!/usr/bin/env python3
"""Evidence-led Introduction and Related Work workflow, version 3.0.

The language model authors prose and assesses entailment. These helpers index
materials, check exact provenance, and publish an explicit runtime contract.
"""
from __future__ import annotations

import argparse
import copy
import csv
import io
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from source_index import (build_scaffold, dump_sections_for_reading,
                          render_dump_sections_md, search_scaffold,
                          inspect_anchor_with_context, normalize_ws)
from contract_io import initialize, compile_result, check_schema

VERSION = "3.0"


def load_json(path):
    def reject(value):
        raise ValueError(f"Non-finite JSON value: {value}")
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), parse_constant=reject)


def write_json(path, value):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                              allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(target)


def write_text(path, text):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def norm(value):
    return normalize_ws(str(value or ""))


def prose(draft):
    manuscript = draft.get("manuscript_text", {})
    if isinstance(manuscript, str):
        return manuscript, ""
    return (str(manuscript.get("introduction_markdown", "")),
            str(manuscript.get("related_work_markdown", "")))


def walk_evidence(obj, path="$"):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "evidence_anchors" and isinstance(value, list):
                for i, ev in enumerate(value):
                    if isinstance(ev, dict):
                        yield f"{path}.{key}[{i}]", ev
            else:
                yield from walk_evidence(value, f"{path}.{key}")
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            yield from walk_evidence(value, f"{path}[{i}]")


def exact_span(quote, text, repair=False):
    """Return a real contiguous source substring; never delete punctuation/signs."""
    if quote and quote in text:
        return quote
    if not repair or len(quote) < 12:
        return None
    # Whitespace/line wrapping may change, scientific signs and case may not.
    pattern = r"\s+".join(re.escape(p) for p in quote.split())
    match = re.search(pattern, text) if pattern else None
    if match:
        return match.group(0)
    if re.search(r"\.{3}|…", quote):
        parts = re.split(r"\s*(?:\[?\.{3,}\]?|\[?…+\]?)\s*", quote)
        if len(parts) > 1 and all(len(p.strip()) >= 8 for p in parts):
            pattern = r"[\s\S]*?".join(re.escape(p.strip()) for p in parts)
            matches = list(re.finditer(pattern, text))
            if len(matches) == 1:
                return matches[0].group(0)
    return None


def check_evidence(scaffold, draft, repair=False):
    errors, warnings, repairs = [], [], []
    anchors = scaffold.get("anchors", [])
    by_id = {}
    for anchor in anchors:
        by_id.setdefault(str(anchor.get("anchor_id")), []).append(anchor)
    count = 0
    for path, ev in walk_evidence(draft):
        count += 1
        aid = str(ev.get("anchor_id") or ev.get("paragraph_id") or "")
        quote = str(ev.get("quote") or ev.get("exact_quote") or "")
        sid = ev.get("source_id")
        choices = [a for a in by_id.get(aid, []) if not sid or a.get("source_id") == sid]
        matched = [(a, exact_span(quote, str(a.get("text", "")), repair)) for a in choices]
        matched = [(a, span) for a, span in matched if span]
        if not matched and repair and len(quote) >= 12:
            # Search only within the stated source; never move evidence across papers.
            candidates = [a for a in anchors if not sid or a.get("source_id") == sid]
            matched = [(a, exact_span(quote, str(a.get("text", "")), True)) for a in candidates]
            matched = [(a, span) for a, span in matched if span]
        if len(matched) != 1:
            errors.append(f"{path}: {'ambiguous' if matched else 'missing/nonverbatim'} source quote ({aid})")
            continue
        anchor, span = matched[0]
        if not repair:
            for key in ("source_id", "page", "source_path"):
                if key in ev and ev[key] != anchor.get(key):
                    errors.append(f"{path}.{key}: does not match the cited source")
        else:
            if aid != anchor.get("anchor_id") or quote != span:
                repairs.append({"path": path, "before_anchor": aid,
                                "after_anchor": anchor.get("anchor_id"), "kind": "exact_locator"})
            for key in ("anchor_id", "source_id", "source_path", "page", "section_id", "bbox"):
                ev[key] = anchor.get(key)
            ev["paragraph_id"] = anchor.get("original_anchor_id", anchor.get("paragraph_id"))
            ev["quote"] = span
            ev["exact_quote"] = span
        if len(quote.strip()) < 12:
            warnings.append(f"{path}: short quote; verify that it supports the complete claim")
    return errors, warnings, repairs, count


def metadata_key(value):
    return re.sub(r"\W+", "", norm(value).casefold())


def author_keys(value):
    if isinstance(value, str):
        return [metadata_key(value)]
    out = []
    for author in value or []:
        if isinstance(author, dict):
            author = author.get("name") or " ".join(str(author.get(k, "")) for k in ("given", "family"))
        out.append(metadata_key(author))
    return out


def doi_key(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", norm(value), flags=re.I).lower()


def citation_binding(citation, candidates):
    identifier = citation.get("candidate_ref_id") or citation.get("ref_id")
    matches = [r for r in candidates if r.get("ref_id") == identifier]
    if not matches:
        title = metadata_key(citation.get("title"))
        matches = [r for r in candidates if title and metadata_key(r.get("title")) == title]
    if citation.get("source_id"):
        matches = [r for r in matches if r.get("source_id") == citation["source_id"]]
    return matches[0] if len(matches) == 1 else None


def numeric_values(text):
    # Formula subscripts, reference numbers and section/figure labels are not measurements.
    text = re.sub(r"\[[^\]\n]+\]", "", text)
    text = re.sub(r"\b(?:Fig(?:ure)?\.?|Table|Section|Eq(?:uation)?\.?)\s*[A-Za-z]?\d+(?:\.\d+)*", "", text, flags=re.I)
    return set(re.findall(r"(?<![A-Za-z\d_])[-+−]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?", text))


def validate_draft(scaffold, draft, case=None, repair=False):
    errors, warnings, repairs, evidence_count = check_evidence(scaffold, draft, repair)
    if case and draft.get("case_id") != case.get("case_id"):
        errors.append("case_id: does not match original input")
    if draft.get("status") not in ("success", "partial", "missing_material", "unreadable", "conflicting", "error"):
        errors.append("status: use an honest documented status")
    intro, related = prose(draft)
    if not intro.strip() and not related.strip():
        errors.append("manuscript_text: no editable prose supplied")
    registry = draft.get("citation_registry", [])
    if not isinstance(registry, list):
        errors.append("citation_registry must be an array")
        registry = []
    candidates = scaffold.get("candidate_references", [])
    ref_ids, bound, markers = set(), {}, {}
    for i, ref in enumerate(registry):
        path = f"citation_registry[{i}]"
        rid = ref.get("ref_id")
        if not rid or rid in ref_ids:
            errors.append(f"{path}: missing/duplicate ref_id")
        ref_ids.add(rid)
        original = citation_binding(ref, candidates)
        if original is None:
            errors.append(f"{path}: no unique supplied bibliography record; add a source-derived metadata record to scaffold")
            continue
        bound[rid] = original
        for key in ("title", "year"):
            expected, actual = original.get(key), ref.get(key)
            if actual not in (None, "", "not_reported") and (expected in (None, "") or metadata_key(actual) != metadata_key(expected)):
                errors.append(f"{path}.{key}: unsupported or changed metadata")
        if ref.get("authors") and author_keys(ref["authors"]) != author_keys(original.get("authors")):
            errors.append(f"{path}.authors: unsupported or changed metadata")
        expected_doi = original.get("doi") or original.get("doi_or_url")
        if ref.get("doi_or_url") and doi_key(ref["doi_or_url"]).startswith("10."):
            if doi_key(ref["doi_or_url"]) != doi_key(expected_doi):
                errors.append(f"{path}.doi_or_url: unsupported DOI")
        expected_venue = original.get("venue") or original.get("venue_or_source")
        if ref.get("venue_or_source") and expected_venue and metadata_key(ref["venue_or_source"]) != metadata_key(expected_venue):
            errors.append(f"{path}.venue_or_source: changed publication venue")
        source_ids = {original.get("source_id"), *(original.get("supporting_source_ids") or [])}
        allowed_anchors = set(original.get("anchor_ids") or [])
        for ev in ref.get("evidence_anchors", []):
            if ev.get("source_id") not in source_ids and ev.get("anchor_id") not in allowed_anchors:
                errors.append(f"{path}: citation evidence belongs to a different paper")
        marker = ref.get("inline_marker") or f"[{rid}]"
        if marker in markers and markers[marker] != rid:
            errors.append(f"{path}: duplicated inline citation marker")
        markers[marker] = rid
        if marker not in intro + "\n" + related:
            warnings.append(f"{path}: bibliography entry is not cited in manuscript")
    text = intro + "\n" + related
    for block in re.findall(r"\[([^\]\n]+)\]", text):
        if re.fullmatch(r"(?:ref-[\w-]+|R\d+|\d+)(?:\s*[,;–-]\s*(?:ref-[\w-]+|R\d+|\d+))*", block):
            ids = []
            for token in re.split(r"\s*[,;]\s*", block):
                interval = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", token)
                if interval:
                    first, last = map(int, interval.groups())
                    if first > last or last - first > 1000:
                        errors.append(f"manuscript_text: malformed citation range [{token}]")
                    else:
                        ids.extend(str(i) for i in range(first, last + 1))
                else:
                    ids.append(token)
            for identifier in ids:
                if f"[{identifier}]" not in markers and identifier not in ref_ids and f"[{block}]" not in markers:
                    errors.append(f"manuscript_text: unknown citation [{identifier}]")
    claims = draft.get("claim_evidence", [])
    if not claims:
        warnings.append("No sentence-level claim_evidence map: quote existence does not establish prose entailment")
    seen_claims = set()
    for i, claim in enumerate(claims):
        path = f"claim_evidence[{i}]"
        cid = claim.get("claim_id")
        if not cid or cid in seen_claims:
            errors.append(f"{path}: missing/duplicate claim_id")
        seen_claims.add(cid)
        statement = norm(claim.get("statement"))
        if not statement or statement not in norm(text):
            errors.append(f"{path}: statement is not a continuous manuscript span")
        kind = claim.get("claim_type")
        evs = claim.get("evidence_anchors", [])
        if kind in ("prior_work", "current_work", "gap_inference") and not evs:
            errors.append(f"{path}: factual/inferred claim lacks evidence")
        if kind in ("prior_work", "current_work", "gap_inference"):
            index = {a.get("anchor_id"): a for a in scaffold.get("anchors", [])}
            if evs and all(index.get(ev.get("anchor_id"), {}).get("scientific_evidence") is False for ev in evs):
                errors.append(f"{path}: bibliographic metadata cannot support a scientific claim")
        if kind == "current_work" and draft.get("source_roles"):
            if any(draft["source_roles"].get(ev.get("source_id")) in ("prior_work", "bibliography") for ev in evs):
                errors.append(f"{path}: current-study claim uses prior-work evidence")
        for rid in claim.get("ref_ids", []):
            if rid not in ref_ids:
                errors.append(f"{path}: unknown reference {rid}")
            elif kind == "prior_work" and rid in bound:
                candidate = bound[rid]
                allowed = {candidate.get("source_id"), *(candidate.get("supporting_source_ids") or [])}
                aids = set(candidate.get("anchor_ids") or [])
                if not any(ev.get("source_id") in allowed or ev.get("anchor_id") in aids for ev in evs):
                    errors.append(f"{path}: claimed reference {rid} has no evidence from that paper")
        quotes = " ".join(str(ev.get("quote", "")) for ev in evs)
        numeric_statement = statement
        for rid in claim.get("ref_ids", []):
            record = next((r for r in registry if r.get("ref_id") == rid), {})
            marker = record.get("inline_marker") or f"[{rid}]"
            numeric_statement = numeric_statement.replace(marker, "")
        unexplained = numeric_values(numeric_statement) - numeric_values(quotes)
        if unexplained and kind in ("prior_work", "current_work"):
            errors.append(f"{path}: numeric values absent from the bound evidence: {sorted(unexplained)}; retain conditions or document a derivation")
        if kind == "gap_inference" and not claim.get("reasoning"):
            errors.append(f"{path}: explain the premise-to-gap inference and its supplied-corpus scope")
    gaps = {g.get("gap_id"): g for g in draft.get("research_gaps", [])}
    for gid, gap in gaps.items():
        if not gid or not gap.get("gap_statement") or not gap.get("evidence_anchors"):
            errors.append(f"research_gaps.{gid}: statement and literature premises required")
        if not gap.get("limitation_premise"):
            errors.append(f"research_gaps.{gid}: explicit limitation premise required")
        for rid in gap.get("derived_from_ref_ids", []):
            if rid not in ref_ids:
                errors.append(f"research_gaps.{gid}: unknown premise reference {rid}")
    roles = draft.get("source_roles", {})
    for i, contribution in enumerate(draft.get("contributions", [])):
        path = f"contributions[{i}]"
        if contribution.get("target_gap_id") not in gaps:
            errors.append(f"{path}: missing or unknown target_gap_id")
        if not contribution.get("scope_and_non_overclaim_boundary"):
            errors.append(f"{path}: scope and non-overclaim boundary required")
        if not contribution.get("corresponding_method_or_section") or not contribution.get("evidence_anchors"):
            errors.append(f"{path}: actual current-study method evidence required")
        evs = contribution.get("evidence_anchors", [])
        if roles and any(roles.get(ev.get("source_id")) in ("prior_work", "bibliography") for ev in evs):
            errors.append(f"{path}: prior-work evidence cannot establish a contribution of this study")
    for i, group in enumerate(draft.get("related_work_taxonomy", [])):
        if not group.get("comparison_dimension") or not group.get("comparative_synthesis"):
            errors.append(f"related_work_taxonomy[{i}]: state a comparison axis and a synthesis")
        for rid in group.get("included_ref_ids", []):
            if rid not in ref_ids:
                errors.append(f"related_work_taxonomy[{i}]: unknown reference {rid}")
    if draft.get("status") == "success" and not claims:
        errors.append("success requires sentence-level claim_evidence; use partial until the audit is complete")
    return {"version": VERSION, "valid": not errors, "errors": errors,
            "warnings": warnings, "repairs": repairs,
            "counts": {"references": len(registry), "claims": len(claims),
                       "evidence_anchors": evidence_count},
            "verification_boundary": "Exact quotes, locators, metadata and local numeric tokens are checked. Entailment, novelty, metric comparability, prose quality and coverage require source-reading review; no benchmark score is inferred."}


def manuscript_markdown(draft):
    intro, related = prose(draft)
    lines = [intro.strip(), related.strip()]
    refs = draft.get("citation_registry", [])
    if refs:
        lines.append("## References\n")
        for ref in refs:
            authors = ref.get("authors") or []
            authors = ", ".join(str(a) for a in authors) if isinstance(authors, list) else str(authors)
            bits = [authors, str(ref.get("year") or "n.d."), ref.get("title"),
                    ref.get("venue_or_source"), ref.get("doi_or_url")]
            lines.append(f"{ref.get('inline_marker') or '[' + str(ref.get('ref_id')) + ']'} "
                         + ". ".join(str(x) for x in bits if x))
    return "\n\n".join(x for x in lines if x) + "\n"


def audit_markdown(draft, report):
    lines = ["# Writing audit", "", f"Run status: {draft.get('status')}",
             "", "## Source boundaries", ""]
    for key, role in draft.get("source_roles", {}).items():
        lines.append(f"- {key}: {role}")
    for title, key in (("Research gaps", "research_gaps"),
                       ("Contribution alignment", "contributions"),
                       ("Uncertainty and missing material", "uncertainty_and_gaps"),
                       ("Change records", "changes")):
        lines.extend(["", f"## {title}", ""])
        for item in draft.get(key, []):
            lines.append("- " + json.dumps(item, ensure_ascii=False))
    lines.extend(["", "## Verification boundary", "", report["verification_boundary"],
                  "", "No platform score or baseline gain is implied by these local checks."])
    return "\n".join(lines) + "\n"


def export_csv(draft, key):
    rows = draft.get(key, [])
    columns = {"claim_evidence": ["claim_id", "statement", "claim_type", "ref_ids", "conditions", "evidence_anchors"],
               "citation_registry": ["ref_id", "title", "authors", "year", "doi_or_url", "evidence_anchors"],
               "related_work_taxonomy": ["group_id", "route_name", "comparison_dimension", "included_ref_ids", "comparative_synthesis"]}[key]
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([json.dumps(row.get(k), ensure_ascii=False) if isinstance(row.get(k), (dict, list))
                         else str(row.get(k) or "") for k in columns])
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init-partial")
    init.add_argument("--case", required=True)
    init.add_argument("--out", required=True)
    init.add_argument("--reason", default="Source reading and writing audit have not yet been completed.")
    scaffold = sub.add_parser("scaffold")
    scaffold.add_argument("input")
    scaffold.add_argument("--out", required=True)
    scaffold.add_argument("--case-id")
    dump = sub.add_parser("dump-sections")
    dump.add_argument("scaffold")
    dump.add_argument("--section")
    dump.add_argument("--out-md")
    search = sub.add_parser("search")
    search.add_argument("scaffold")
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=12)
    anchor = sub.add_parser("anchor")
    anchor.add_argument("scaffold")
    anchor.add_argument("--id", required=True)
    anchor.add_argument("--context", type=int, default=1)
    for name in ("validate", "compile", "finish"):
        command = sub.add_parser(name)
        command.add_argument("--scaffold", required=True)
        command.add_argument("--draft", "--notes", dest="draft", required=True)
        command.add_argument("--case", required=True)
        command.add_argument("--auto-repair", action="store_true")
        command.add_argument("--report")
        command.add_argument("--out", default="/app/output/result.json")
        command.add_argument("--out-md")
        command.add_argument("--out-citations-csv")
        command.add_argument("--out-taxonomy-csv")
    args = parser.parse_args()
    if args.command == "init-partial":
        partial = initialize(load_json(args.case), args.reason)
        write_json(args.out, partial)
        print(json.dumps({"status": "partial", "out": args.out,
                          "note": "An early checkpoint may not satisfy content/minItems constraints; complete it from actual sources."}))
        return 0
    if args.command == "scaffold":
        result = build_scaffold(args.input, args.case_id)
        write_json(args.out, result)
        print(json.dumps({"out": args.out, "sources": len(result.get("sources", [])),
                          "anchors": len(result.get("anchors", [])), "warnings": result.get("warnings", [])}, ensure_ascii=False))
        return 0
    if args.command in ("search", "anchor", "dump-sections"):
        scaf = load_json(args.scaffold)
        if args.command == "search":
            value = search_scaffold(scaf, args.query, args.limit)
        elif args.command == "anchor":
            value = inspect_anchor_with_context(scaf, args.id, args.context)
        else:
            value = dump_sections_for_reading(scaf, args.section)
            if args.out_md:
                write_text(args.out_md, render_dump_sections_md(value))
                value = {"out": args.out_md, "note": "Full reading pack saved without truncation. Read it in bounded sections."}
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    scaf, draft, case = load_json(args.scaffold), load_json(args.draft), load_json(args.case)
    report = validate_draft(scaf, draft, case, args.auto_repair)
    candidate, contract_report = compile_result(draft, case)
    report["contract"] = contract_report
    report["valid"] = report["valid"] and contract_report["valid"]
    out_dir = Path(args.out).parent
    if args.command == "finish":
        out_dir.mkdir(parents=True, exist_ok=True)
        args.out_md = args.out_md or str(out_dir / "manuscript.md")
        args.out_citations_csv = args.out_citations_csv or str(out_dir / "citation_coverage.csv")
        args.out_taxonomy_csv = args.out_taxonomy_csv or str(out_dir / "related_work_taxonomy.csv")
        write_json(out_dir / "writing_audit.json", draft)
        write_text(out_dir / "writing_audit.md", audit_markdown(draft, report))
        write_text(out_dir / "claim_evidence.csv", export_csv(draft, "claim_evidence"))
    if args.out_md:
        write_text(args.out_md, manuscript_markdown(draft))
    for output, key in ((args.out_citations_csv, "citation_registry"),
                        (args.out_taxonomy_csv, "related_work_taxonomy")):
        if output:
            write_text(output, export_csv(draft, key))
    if args.auto_repair:
        write_json(args.draft, draft)
    if args.report or args.command == "finish":
        write_json(args.report or out_dir / "validation_report.json", report)
    if args.command in ("compile", "finish"):
        if report["valid"]:
            write_json(args.out, candidate)
        else:
            # Keep the last honest checkpoint; put the failed candidate elsewhere.
            write_json(out_dir / "result_candidate.json", candidate)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "error", "detail": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
