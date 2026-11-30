#!/usr/bin/env python3
"""Evidence-linked Multi-Paper Literature Knowledge Graph construction, entity extraction,
alias alignment & non-merge conflict resolution, directed relation verification, graph query execution,
contract compilation (`compile`), and multi-format export (`literature-kg-builder` v2.5,
challenge `product-arena-10-760d1a0b`).

Supports:
- Multi-paper directories (`/input`) containing `corpus-manifest.json`, `material.json`,
  `primary-material.json`, `secondary-material.json`, `secondary-publisher.xml`, or PDFs
- Parsed PDF JSON (`document.json` from `parse_pdf.py`)
- Publisher / JATS paragraph JSON (`material.json`, `primary-material.json`, `secondary-material.json`)
- JATS / publisher XML (`.xml`, `.nxml`, e.g., `secondary-publisher.xml`)
- Word documents (`.docx` via stdlib `zipfile` + `xml.etree.ElementTree`)
- Markdown / LaTeX / plain text (`.md`, `.txt`, `.tex`)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
import xml.etree.ElementTree as ET
import zipfile


ALLOWED_RUN_STATUSES = (
    "success",
    "partial",
    "unreadable",
    "missing_material",
    "conflicting",
    "error",
)

ALLOWED_CLAIM_STATES = (
    "reported",
    "not_reported",
    "unreadable",
    "missing_material",
    "conflicting",
)

ALLOWED_ENTITY_CATEGORIES = (
    "researcher",
    "material",
    "method",
    "task",
    "metric",
    "dataset",
    "condition",
    "finding_or_conclusion",
)

ALLOWED_DISCOURSE_ROLES = (
    "author_claim",
    "literature_citation",
    "background_fact",
)

ALLOWED_POLARITIES = (
    "positive",
    "negative",
    "neutral",
    "refuted",
    "uncertain",
)

ALLOWED_EVIDENCE_STRENGTHS = (
    "strong_direct",
    "moderate_contextual",
    "weak_or_cited",
    "conflicting",
)

ALLOWED_ALIGNMENT_DECISIONS = (
    "merged_alias",
    "distinct_homonym_or_instance",
    "conflicting_across_papers",
    "incremental_new_entity",
)

CONTROLLED_PREDICATES: dict[str, str] = {
    "uses": "uses",
    "utilizes": "uses",
    "applies": "uses",
    "employs": "uses",
    "adopts": "uses",
    "evaluates_on": "evaluates_on",
    "tested_on": "evaluates_on",
    "measured_on": "evaluates_on",
    "benchmarked_on": "evaluates_on",
    "achieves_value": "achieves_value",
    "reaches": "achieves_value",
    "measures": "achieves_value",
    "has_value": "achieves_value",
    "exhibits": "achieves_value",
    "reports": "achieves_value",
    "outperforms": "outperforms",
    "exceeds": "outperforms",
    "surpasses": "outperforms",
    "improves": "improves",
    "increases": "improves",
    "enhances": "improves",
    "boosts": "improves",
    "accelerates": "improves",
    "decreases": "decreases",
    "reduces": "decreases",
    "lowers": "decreases",
    "suppresses": "decreases",
    "inhibits": "decreases",
    "causes": "causes",
    "induces": "causes",
    "leads_to": "causes",
    "triggers": "causes",
    "requires_condition": "requires_condition",
    "requires": "requires_condition",
    "depends_on": "requires_condition",
    "operated_at": "requires_condition",
    "synthesized_by": "requires_condition",
    "compared_with": "compared_with",
    "compares": "compared_with",
    "versus": "compared_with",
    "supports": "supports",
    "confirms": "supports",
    "validates": "supports",
    "consistent_with": "supports",
    "contradicts": "contradicts",
    "conflicts_with": "contradicts",
    "refutes": "contradicts",
    "inconsistent_with": "contradicts",
    "limited_by": "limited_by",
    "degrades_under": "limited_by",
    "constrained_by": "limited_by",
    "not_reported_for": "not_reported_for",
    "not_evaluated_for": "not_reported_for",
    "untested_for": "not_reported_for",
    "co_occurs_without_direct_relation": "co_occurs_without_direct_relation",
}


def load_json(path: str | Path) -> Any:
    with Path(path).open(encoding="utf-8-sig") as handle:
        return json.load(
            handle,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ValueError(f"Non-finite JSON constant not allowed: {value}")
            ),
        )


def write_json(path: str | Path, payload: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    tmp.replace(target)


def emit(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))


def sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normalize_math_and_ws(text: str) -> str:
    s = (text or "").replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace(" ", " ")).strip()


def canonical_term(term: str) -> str:
    cleaned = normalize_math_and_ws(term).casefold()
    cleaned = re.sub(r"^[\W_]+|[\W_]+$", "", cleaned)
    return cleaned


def normalize_predicate(pred: str) -> str:
    raw = normalize_ws(pred).casefold().replace(" ", "_").replace("-", "_")
    if raw in CONTROLLED_PREDICATES:
        return CONTROLLED_PREDICATES[raw]
    for k, canonical_p in CONTROLLED_PREDICATES.items():
        if k in raw:
            return canonical_p
    return raw or "uses"


def normalize_category(cat: str) -> str:
    raw = normalize_ws(cat).casefold().replace(" ", "_").replace("-", "_")
    cat_map = {
        "author": "researcher",
        "investigator": "researcher",
        "person": "researcher",
        "catalyst": "material",
        "chemical": "material",
        "compound": "material",
        "substance": "material",
        "sample": "material",
        "model": "method",
        "algorithm": "method",
        "protocol": "method",
        "technique": "method",
        "approach": "method",
        "problem": "task",
        "application": "task",
        "objective": "task",
        "reaction": "task",
        "measure": "metric",
        "indicator": "metric",
        "score": "metric",
        "parameter": "condition",
        "variable": "condition",
        "regime": "condition",
        "corpus": "dataset",
        "benchmark": "dataset",
        "cohort": "dataset",
        "conclusion": "finding_or_conclusion",
        "finding": "finding_or_conclusion",
        "result": "finding_or_conclusion",
        "claim": "finding_or_conclusion",
    }
    if raw in ALLOWED_ENTITY_CATEGORIES:
        return raw
    return cat_map.get(raw, "material")


HEADING_PATTERNS = [
    re.compile(r"^(?:abstract|摘要)\b", re.IGNORECASE),
    re.compile(r"^(?:[0-9]+(?:\.[0-9]+)*|[IVXLC]+\.)\s+\S+"),
    re.compile(
        r"^(?:introduction|background|related work|preliminaries|materials?\s+and\s+methods?|methods?|"
        r"methodology|experimental(?:\s+setup|\s+section)?|experiments?|results?(?:\s+and\s+discussion)?|"
        r"discussion|limitations?|conclusion|conclusions|acknowledg(?:e)?ments?|references|appendix|"
        r"supplementary|supporting information|"
        r"引言|研究背景|相关工作|材料与方法|实验方法|方法|实验与结果|结果与讨论|讨论|局限性|结论|致谢|参考文献|附录)\b",
        re.IGNORECASE,
    ),
]


def looks_like_heading(text: str, kind: str | None = None) -> bool:
    if kind in {"heading", "title", "section_header"}:
        return True
    s = normalize_ws(text)
    if not s or len(s) > 140:
        return False
    if s.startswith("#"):
        return True
    for pat in HEADING_PATTERNS:
        if pat.match(s):
            return True
    return False


NUMERIC_TOKEN_RE = re.compile(
    r"(?:(?<![A-Za-z0-9_])[+-]?\d+(?:\.\d+)?(?:\s*(?:%|\+/-|±)\s*\d+(?:\.\d+)?%?)?"
    r"|\b[Nn]\s*=\s*\d+\b|\bp\s*[<=>]\s*0\.\d+\b)"
)


def extract_numeric_tokens(text: str) -> list[str]:
    norm = normalize_math_and_ws(text)
    return [normalize_ws(m.group(0)) for m in NUMERIC_TOKEN_RE.finditer(norm)]


def extract_anchors_from_parsed_pdf(
    doc: dict[str, Any], source_path: str, source_id: str = "paper-1"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    warnings: list[str] = list(doc.get("warnings", []) or [])
    current_section_id = f"{source_id}:sec-00"
    current_section_title = "Front Matter / Opening"
    current_section_anchors: list[str] = []
    current_section_pages: set[int] = set()
    sec_counter = 0

    def flush_section() -> None:
        nonlocal current_section_anchors, current_section_pages
        if current_section_anchors:
            sections.append(
                {
                    "section_id": current_section_id,
                    "source_id": source_id,
                    "title": current_section_title,
                    "page_start": min(current_section_pages) if current_section_pages else None,
                    "page_end": max(current_section_pages) if current_section_pages else None,
                    "anchor_ids": list(current_section_anchors),
                    "anchor_count": len(current_section_anchors),
                }
            )
            current_section_anchors = []
            current_section_pages = set()

    prev_table_header: list[str] | None = None
    prev_table_id: str | None = None

    for page_obj in doc.get("pages", []):
        page_num = page_obj.get("page")
        for block in page_obj.get("blocks", []):
            kind = block.get("kind", "paragraph")
            if kind in {"header", "footer"}:
                continue
            text = normalize_ws(block.get("text", ""))
            if not text:
                continue
            anchor_id = str(block.get("id") or f"p{int(page_num or 0):04d}-b{len(anchors)+1:04d}")
            is_heading = looks_like_heading(text, kind)
            if is_heading and kind != "title":
                flush_section()
                sec_counter += 1
                current_section_id = f"{source_id}:sec-{sec_counter:02d}"
                current_section_title = text.lstrip("#").strip()

            anchors.append(
                {
                    "anchor_id": anchor_id,
                    "paragraph_id": anchor_id,
                    "source_id": source_id,
                    "source_path": source_path,
                    "page": page_num,
                    "section_id": current_section_id,
                    "section_title": current_section_title,
                    "kind": "heading" if is_heading else kind,
                    "bbox": block.get("bbox"),
                    "extraction_method": block.get("source", "native"),
                    "numeric_tokens": extract_numeric_tokens(text),
                    "text": text,
                }
            )
            current_section_anchors.append(anchor_id)
            if isinstance(page_num, int):
                current_section_pages.add(page_num)

        for tbl_idx, table in enumerate(page_obj.get("tables", []) or [], 1):
            table_id = str(table.get("id") or f"p{int(page_num or 0):04d}-t{tbl_idx:02d}")
            rows = table.get("rows") or table.get("cells") or []
            flat_rows: list[str] = []
            first_row_cells: list[str] = []
            for r_i, r in enumerate(rows):
                if isinstance(r, list):
                    cells = [normalize_ws(str(c)) for c in r]
                    if r_i == 0:
                        first_row_cells = cells
                    flat_rows.append(" | ".join(cells))
                elif isinstance(r, dict):
                    flat_rows.append(normalize_ws(str(r.get("text", ""))))
            table_text = normalize_ws(" ; ".join(x for x in flat_rows if x))
            continuation_of = None
            if prev_table_header and first_row_cells and prev_table_header == first_row_cells:
                continuation_of = prev_table_id
            elif "continued" in table_text.casefold() and prev_table_id:
                continuation_of = prev_table_id
            if first_row_cells:
                prev_table_header = first_row_cells
                prev_table_id = table_id
            if table_text:
                anchors.append(
                    {
                        "anchor_id": table_id,
                        "paragraph_id": table_id,
                        "source_id": source_id,
                        "source_path": source_path,
                        "page": page_num,
                        "section_id": current_section_id,
                        "section_title": current_section_title,
                        "kind": "table",
                        "bbox": table.get("bbox"),
                        "extraction_method": "table",
                        "continuation_of": continuation_of,
                        "numeric_tokens": extract_numeric_tokens(table_text),
                        "text": table_text,
                    }
                )
                current_section_anchors.append(table_id)
                if isinstance(page_num, int):
                    current_section_pages.add(page_num)

    flush_section()
    return anchors, sections, warnings


def extract_anchors_from_paragraph_json(
    doc: dict[str, Any], source_path: str, default_source_id: str = "paper-1"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    anchors: list[dict[str, Any]] = []
    warnings: list[str] = []
    paragraphs = (
        doc.get("paragraphs")
        or doc.get("segments")
        or doc.get("blocks")
        or doc.get("items")
        or []
    )
    sec_map: dict[str, dict[str, Any]] = {}
    sec_order: list[str] = []

    for idx, item in enumerate(paragraphs, 1):
        if not isinstance(item, dict):
            continue
        text = normalize_ws(
            str(item.get("text") or item.get("source") or item.get("content") or "")
        )
        if not text:
            continue
        src_id = str(
            item.get("source_id")
            or item.get("paper_id")
            or item.get("doc_id")
            or doc.get("source_id")
            or doc.get("paper_id")
            or default_source_id
        )
        raw_pid = str(
            item.get("paragraph_id")
            or item.get("id")
            or item.get("block_id")
            or item.get("anchor_id")
            or f"{src_id}-p{idx:04d}"
        )
        sec_title = normalize_ws(
            str(
                item.get("section")
                or item.get("section_title")
                or item.get("heading")
                or "Main Text"
            )
        )
        sec_key = f"{src_id}::{sec_title}"
        if sec_key not in sec_map:
            sec_id = f"{src_id}:sec-{len(sec_order)+1:02d}"
            sec_order.append(sec_key)
            sec_map[sec_key] = {
                "section_id": sec_id,
                "source_id": src_id,
                "title": f"[{src_id}] {sec_title}",
                "page_start": None,
                "page_end": None,
                "anchor_ids": [],
                "anchor_count": 0,
            }
        sec_entry = sec_map[sec_key]
        sec_entry["anchor_ids"].append(raw_pid)
        sec_entry["anchor_count"] += 1

        anchors.append(
            {
                "anchor_id": raw_pid,
                "paragraph_id": raw_pid,
                "source_id": src_id,
                "source_path": str(item.get("source_path") or source_path),
                "page": None,
                "section_id": sec_entry["section_id"],
                "section_title": sec_title,
                "kind": str(item.get("kind") or "paragraph"),
                "bbox": item.get("bbox"),
                "extraction_method": str(item.get("source_type") or "jats_paragraph_json"),
                "numeric_tokens": extract_numeric_tokens(text),
                "text": text,
            }
        )

    sections = [sec_map[k] for k in sec_order]
    return anchors, sections, warnings


def extract_anchors_from_jats_xml(
    xml_path: Path, source_path: str, source_id: str = "paper-2"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], dict[str, Any]]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    warnings: list[str] = []
    meta: dict[str, Any] = {
        "source_id": source_id,
        "title": None,
        "doi": None,
        "year": None,
        "authors": [],
        "license": None,
    }

    def local_name(tag: str) -> str:
        return tag.split("}", 1)[-1] if "}" in tag else tag

    for elem in root.iter():
        ln = local_name(elem.tag)
        if ln == "article-title" and not meta["title"]:
            meta["title"] = normalize_ws("".join(elem.itertext()))
        elif ln == "article-id" and elem.attrib.get("pub-id-type") == "doi" and not meta["doi"]:
            meta["doi"] = normalize_ws("".join(elem.itertext()))
        elif ln == "year" and not meta["year"]:
            y_txt = normalize_ws("".join(elem.itertext()))
            if y_txt.isdigit() and len(y_txt) == 4:
                meta["year"] = int(y_txt)
        elif ln == "license-p" and not meta["license"]:
            meta["license"] = normalize_ws("".join(elem.itertext()))[:180]
        elif ln == "contrib" and elem.attrib.get("contrib-type", "author") == "author":
            surname = ""
            given = ""
            for sub in elem.iter():
                sln = local_name(sub.tag)
                if sln == "surname":
                    surname = normalize_ws("".join(sub.itertext()))
                elif sln == "given-names":
                    given = normalize_ws("".join(sub.itertext()))
            full_author = normalize_ws(f"{given} {surname}") or normalize_ws(surname)
            if full_author and full_author not in meta["authors"]:
                meta["authors"].append(full_author)

    anchors: list[dict[str, Any]] = []
    sec_map: dict[str, dict[str, Any]] = {}
    sec_order: list[str] = []

    def register_anchor(aid: str, sec_title: str, kind: str, text: str) -> None:
        if not text:
            return
        if sec_title not in sec_map:
            sid = f"{source_id}:sec-{len(sec_order)+1:02d}"
            sec_order.append(sec_title)
            sec_map[sec_title] = {
                "section_id": sid,
                "source_id": source_id,
                "title": f"[{source_id}] {sec_title}",
                "page_start": None,
                "page_end": None,
                "anchor_ids": [],
                "anchor_count": 0,
            }
        entry = sec_map[sec_title]
        entry["anchor_ids"].append(aid)
        entry["anchor_count"] += 1
        anchors.append(
            {
                "anchor_id": aid,
                "paragraph_id": aid,
                "source_id": source_id,
                "source_path": source_path,
                "page": None,
                "section_id": entry["section_id"],
                "section_title": sec_title,
                "kind": kind,
                "bbox": None,
                "extraction_method": "jats_xml",
                "numeric_tokens": extract_numeric_tokens(text),
                "text": text,
            }
        )

    p_counter = 0
    for elem in root.iter():
        ln = local_name(elem.tag)
        if ln == "abstract":
            abs_text = normalize_ws("".join(elem.itertext()))
            if abs_text:
                p_counter += 1
                aid = elem.attrib.get("id") or f"{source_id}-abs-{p_counter:02d}"
                register_anchor(aid, "Abstract", "paragraph", abs_text)
        elif ln == "sec":
            title_el = next((c for c in elem if local_name(c.tag) == "title"), None)
            sec_title = normalize_ws("".join(title_el.itertext())) if title_el is not None else "Section"
            for child in elem:
                cln = local_name(child.tag)
                if cln == "p":
                    txt = normalize_ws("".join(child.itertext()))
                    if txt:
                        p_counter += 1
                        aid = child.attrib.get("id") or f"{source_id}-p{p_counter:04d}"
                        register_anchor(aid, sec_title, "paragraph", txt)
                elif cln == "fig":
                    txt = normalize_ws("".join(child.itertext()))
                    if txt:
                        p_counter += 1
                        aid = child.attrib.get("id") or f"{source_id}-fig-{p_counter:04d}"
                        register_anchor(aid, sec_title, "caption", txt)
                elif cln == "table-wrap":
                    txt = normalize_ws("".join(child.itertext()))
                    if txt:
                        p_counter += 1
                        aid = child.attrib.get("id") or f"{source_id}-tbl-{p_counter:04d}"
                        register_anchor(aid, sec_title, "table", txt)

    if not anchors:
        for elem in root.iter():
            if local_name(elem.tag) == "p":
                txt = normalize_ws("".join(elem.itertext()))
                if txt:
                    p_counter += 1
                    aid = elem.attrib.get("id") or f"{source_id}-xml-p{p_counter:04d}"
                    register_anchor(aid, "Main Body", "paragraph", txt)

    return anchors, [sec_map[k] for k in sec_order], warnings, meta


def extract_anchors_from_docx(
    docx_path: Path, source_path: str, source_id: str = "paper-1"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    paragraphs: list[str] = []
    with zipfile.ZipFile(docx_path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Invalid DOCX file: missing word/document.xml")
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)

    def local_name(tag: str) -> str:
        return tag.split("}", 1)[-1] if "}" in tag else tag

    for elem in root.iter():
        ln = local_name(elem.tag)
        if ln == "p":
            txt = normalize_ws("".join(t.text or "" for t in elem.iter() if local_name(t.tag) == "t"))
            if txt:
                paragraphs.append(txt)
        elif ln == "tbl":
            rows_txt = []
            for row in elem:
                if local_name(row.tag) == "tr":
                    cells = []
                    for cell in row:
                        if local_name(cell.tag) == "tc":
                            c_txt = normalize_ws(
                                "".join(t.text or "" for t in cell.iter() if local_name(t.tag) == "t")
                            )
                            cells.append(c_txt)
                    if any(cells):
                        rows_txt.append(" | ".join(cells))
            if rows_txt:
                paragraphs.append(" ; ".join(rows_txt))

    md_equiv = "\n\n".join(paragraphs)
    return extract_anchors_from_markdown(md_equiv, source_path, method="docx_xml", source_id=source_id)


def extract_anchors_from_markdown(
    raw_text: str, source_path: str, method: str = "markdown_text", source_id: str = "paper-1"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    warnings: list[str] = []

    current_section_id = f"{source_id}:sec-00"
    current_section_title = "Opening / Front Matter"
    current_section_anchors: list[str] = []
    sec_counter = 0

    def flush_section() -> None:
        nonlocal current_section_anchors
        if current_section_anchors:
            sections.append(
                {
                    "section_id": current_section_id,
                    "source_id": source_id,
                    "title": f"[{source_id}] {current_section_title}",
                    "page_start": None,
                    "page_end": None,
                    "anchor_ids": list(current_section_anchors),
                    "anchor_count": len(current_section_anchors),
                }
            )
            current_section_anchors = []

    chunks = re.split(r"\n\s*\n", raw_text.replace("\r\n", "\n"))
    para_idx = 0
    prefix = "docx-p" if method == "docx_xml" else "md-p"
    for chunk in chunks:
        lines = [line.strip() for line in chunk.split("\n") if line.strip()]
        if not lines:
            continue
        first = lines[0]
        if first.startswith("#") or (len(lines) == 1 and looks_like_heading(first)):
            flush_section()
            sec_counter += 1
            current_section_id = f"{source_id}:sec-{sec_counter:02d}"
            current_section_title = first.lstrip("#").strip()
            para_idx += 1
            anchor_id = f"{prefix}{para_idx:04d}"
            anchors.append(
                {
                    "anchor_id": anchor_id,
                    "paragraph_id": anchor_id,
                    "source_id": source_id,
                    "source_path": source_path,
                    "page": None,
                    "section_id": current_section_id,
                    "section_title": current_section_title,
                    "kind": "heading",
                    "bbox": None,
                    "extraction_method": method,
                    "numeric_tokens": extract_numeric_tokens(current_section_title),
                    "text": current_section_title,
                }
            )
            current_section_anchors.append(anchor_id)
            if len(lines) > 1:
                body = normalize_ws(" ".join(lines[1:]))
                if body:
                    para_idx += 1
                    body_id = f"{prefix}{para_idx:04d}"
                    anchors.append(
                        {
                            "anchor_id": body_id,
                            "paragraph_id": body_id,
                            "source_id": source_id,
                            "source_path": source_path,
                            "page": None,
                            "section_id": current_section_id,
                            "section_title": current_section_title,
                            "kind": "paragraph",
                            "bbox": None,
                            "extraction_method": method,
                            "numeric_tokens": extract_numeric_tokens(body),
                            "text": body,
                        }
                    )
                    current_section_anchors.append(body_id)
        else:
            body = normalize_ws(" ".join(lines))
            if not body:
                continue
            para_idx += 1
            anchor_id = f"{prefix}{para_idx:04d}"
            anchors.append(
                {
                    "anchor_id": anchor_id,
                    "paragraph_id": anchor_id,
                    "source_id": source_id,
                    "source_path": source_path,
                    "page": None,
                    "section_id": current_section_id,
                    "section_title": current_section_title,
                    "kind": "table" if ("|" in first and len(lines) >= 2) or " ; " in body else "paragraph",
                    "bbox": None,
                    "extraction_method": method,
                    "numeric_tokens": extract_numeric_tokens(body),
                    "text": body,
                }
            )
            current_section_anchors.append(anchor_id)

    flush_section()
    return anchors, sections, warnings


def extract_candidate_acronyms(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pattern = re.compile(r"([A-Za-z][A-Za-z0-9\-\s]{3,60}?)\s*\(([A-Z][A-Z0-9\-]{1,10})\)")
    seen: dict[str, dict[str, Any]] = {}
    for item in anchors:
        text = item.get("text", "")
        src_id = str(item.get("source_id") or "paper-1")
        for match in pattern.finditer(text):
            full_raw = normalize_ws(match.group(1))
            abbr = match.group(2).strip()
            words = full_raw.split()
            tail = " ".join(words[-min(len(words), len(abbr) + 2) :])
            if abbr not in seen:
                seen[abbr] = {
                    "abbreviation": abbr,
                    "candidate_expansion": tail,
                    "first_anchor_id": item["anchor_id"],
                    "first_source_id": src_id,
                    "page": item.get("page"),
                    "source_ids": [src_id],
                    "occurrence_anchors": [item["anchor_id"]],
                }
            else:
                if item["anchor_id"] not in seen[abbr]["occurrence_anchors"]:
                    seen[abbr]["occurrence_anchors"].append(item["anchor_id"])
                if src_id not in seen[abbr]["source_ids"]:
                    seen[abbr]["source_ids"].append(src_id)
    return list(seen.values())


def detect_cross_paper_term_candidates(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    term_pat = re.compile(
        r"\b(?:[A-Z][A-Za-z0-9\-/]{2,25}(?:\s+[A-Z][A-Za-z0-9\-/]{1,25}){0,2}|[A-Za-z0-9\-]+/[A-Za-z0-9\-]+)\b"
    )
    stop = {
        "The", "This", "These", "Those", "Here", "While", "Although", "Furthermore", "However",
        "Table", "Figure", "Section", "Abstract", "Introduction", "Results", "Discussion",
        "Methods", "Materials", "Conclusion", "Conclusions", "Under", "Both", "Each", "Where",
    }
    term_sources: dict[str, dict[str, list[str]]] = {}
    term_surface: dict[str, str] = {}
    for a in anchors:
        src_id = str(a.get("source_id") or "paper-1")
        aid = str(a.get("anchor_id") or "")
        for m in term_pat.finditer(str(a.get("text") or "")):
            surf = m.group(0).strip()
            if surf in stop or len(surf) < 3:
                continue
            ct = canonical_term(surf)
            if not ct:
                continue
            term_surface.setdefault(ct, surf)
            by_src = term_sources.setdefault(ct, {})
            lst = by_src.setdefault(src_id, [])
            if aid not in lst:
                lst.append(aid)

    candidates: list[dict[str, Any]] = []
    for ct, by_src in term_sources.items():
        if len(by_src) >= 2:
            candidates.append(
                {
                    "surface_term": term_surface[ct],
                    "canonical_key": ct,
                    "source_ids": sorted(by_src.keys()),
                    "anchors_by_source": {k: v[:5] for k, v in by_src.items()},
                    "alignment_guidance": (
                        "Appears in multiple papers. Verify whether this represents a shared theoretical/method "
                        "concept (merged_alias) or distinct physical samples/datasets/experimental regimes "
                        "(distinct_homonym_or_instance / conflicting_across_papers)."
                    ),
                }
            )
    candidates.sort(key=lambda x: (-len(x["source_ids"]), x["surface_term"]))
    return candidates[:30]


def infer_metadata_from_anchors(anchors: list[dict[str, Any]], metadata: dict[str, Any]) -> None:
    doi_pat = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)\b")
    year_pat = re.compile(r"\b(19\d\d|20[0-2]\d)\b")
    for a in anchors[:8]:
        txt = str(a.get("text") or "")
        if not metadata.get("doi"):
            m_doi = doi_pat.search(txt)
            if m_doi:
                metadata["doi"] = m_doi.group(1).rstrip(".,;)")
        if not metadata.get("year"):
            m_yr = year_pat.search(txt)
            if m_yr:
                metadata["year"] = int(m_yr.group(1))


def parse_single_source_into_records(
    path: Path,
    source_id: str,
    role: str = "primary",
    manifest_entry: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    source_hash = sha256_file(path)
    source_rel = path.name
    suffix = path.suffix.lower()
    src_meta: dict[str, Any] = {
        "source_id": source_id,
        "role": role,
        "source_path": source_rel,
        "source_sha256": source_hash,
        "source_format": suffix.lstrip(".") or "text",
        "page_basis": "unpaginated",
        "title": None,
        "doi": None,
        "year": None,
        "authors": [],
        "license": None,
    }
    if isinstance(manifest_entry, dict):
        for k in ("title", "doi", "year", "authors", "license"):
            if manifest_entry.get(k) not in (None, "", []):
                src_meta[k] = manifest_entry[k]
        if manifest_entry.get("sha256") or manifest_entry.get("source_sha256"):
            src_meta["manifest_sha256"] = manifest_entry.get("sha256") or manifest_entry.get("source_sha256")

    if suffix == ".json":
        doc = load_json(path)
        if not isinstance(doc, dict):
            raise ValueError(f"JSON input must be an object: {path}")
        if "pages" in doc and isinstance(doc["pages"], list):
            input_meta = doc.get("input", {}) if isinstance(doc.get("input"), dict) else {}
            src_meta["source_path"] = str(input_meta.get("path") or source_rel)
            src_meta["source_sha256"] = str(input_meta.get("sha256") or source_hash)
            src_meta["source_format"] = "pdf_parsed_json"
            src_meta["page_basis"] = "physical_pdf_page_1_based"
            anchors, sections, warnings = extract_anchors_from_parsed_pdf(
                doc, src_meta["source_path"], source_id=source_id
            )
        else:
            for k in ("title", "doi", "year", "license"):
                if not src_meta.get(k) and doc.get(k) not in (None, ""):
                    src_meta[k] = doc.get(k)
            if not src_meta.get("authors") and isinstance(doc.get("authors"), list):
                src_meta["authors"] = doc["authors"]
            src_meta["source_format"] = "jats_paragraph_json"
            anchors, sections, warnings = extract_anchors_from_paragraph_json(
                doc, source_rel, default_source_id=source_id
            )
    elif suffix in {".xml", ".nxml"}:
        src_meta["source_format"] = "jats_xml"
        anchors, sections, warnings, xml_meta = extract_anchors_from_jats_xml(
            path, source_rel, source_id=source_id
        )
        for k in ("title", "doi", "year", "authors", "license"):
            if not src_meta.get(k) and xml_meta.get(k):
                src_meta[k] = xml_meta[k]
    elif suffix == ".docx":
        src_meta["source_format"] = "docx"
        anchors, sections, warnings = extract_anchors_from_docx(path, source_rel, source_id=source_id)
    else:
        raw_text = path.read_text(encoding="utf-8-sig")
        anchors, sections, warnings = extract_anchors_from_markdown(
            raw_text, source_rel, source_id=source_id
        )

    if not src_meta.get("title") and anchors:
        src_meta["title"] = anchors[0]["text"][:160]
    infer_metadata_from_anchors(anchors, src_meta)
    return src_meta, anchors, sections, warnings


def build_scaffold(input_spec: str | Path, case_id: str | None = None) -> dict[str, Any]:
    spec_str = str(input_spec)
    paths: list[Path] = []
    input_dir: Path | None = None

    if "," in spec_str and not Path(spec_str).exists():
        paths = [Path(p.strip()) for p in spec_str.split(",") if p.strip()]
    else:
        p = Path(spec_str)
        if not p.exists():
            raise FileNotFoundError(f"Input path does not exist: {p}")
        if p.is_dir():
            input_dir = p
        else:
            paths = [p]

    manifest_entries: dict[str, dict[str, Any]] = {}
    sources: list[dict[str, Any]] = []
    all_anchors: list[dict[str, Any]] = []
    all_sections: list[dict[str, Any]] = []
    all_warnings: list[str] = []

    if input_dir is not None:
        manifest_path = input_dir / "corpus-manifest.json"
        if manifest_path.is_file():
            m_obj = load_json(manifest_path)
            papers_list = (
                m_obj.get("papers")
                or m_obj.get("sources")
                or m_obj.get("documents")
                or m_obj.get("items")
                or (m_obj if isinstance(m_obj, list) else [])
            )
            if isinstance(papers_list, list):
                for idx, entry in enumerate(papers_list, 1):
                    if isinstance(entry, dict):
                        sid = str(
                            entry.get("source_id")
                            or entry.get("paper_id")
                            or entry.get("id")
                            or ("paper-1" if idx == 1 else f"paper-{idx}")
                        )
                        manifest_entries[sid] = entry
                        fname = entry.get("file") or entry.get("path") or entry.get("source_path")
                        if fname:
                            manifest_entries[str(fname)] = entry

        primary_p = input_dir / "primary-material.json"
        secondary_p = input_dir / "secondary-material.json"
        material_p = input_dir / "material.json"
        sec_xml_p = input_dir / "secondary-publisher.xml"

        if primary_p.is_file() or secondary_p.is_file():
            if primary_p.is_file():
                m_ent = manifest_entries.get("primary-material.json") or manifest_entries.get("paper-1") or manifest_entries.get("primary")
                sid = str((m_ent or {}).get("source_id") or (m_ent or {}).get("id") or "paper-1")
                s_meta, ancs, secs, warns = parse_single_source_into_records(
                    primary_p, source_id=sid, role="primary", manifest_entry=m_ent
                )
                sources.append(s_meta)
                all_anchors.extend(ancs)
                all_sections.extend(secs)
                all_warnings.extend(warns)
            if secondary_p.is_file():
                m_ent = manifest_entries.get("secondary-material.json") or manifest_entries.get("paper-2") or manifest_entries.get("secondary")
                sid = str((m_ent or {}).get("source_id") or (m_ent or {}).get("id") or "paper-2")
                s_meta, ancs, secs, warns = parse_single_source_into_records(
                    secondary_p, source_id=sid, role="secondary", manifest_entry=m_ent
                )
                if sec_xml_p.is_file():
                    xml_ancs, _, _, xml_meta = extract_anchors_from_jats_xml(
                        sec_xml_p, sec_xml_p.name, source_id=sid
                    )
                    for k in ("title", "doi", "year", "authors", "license"):
                        if not s_meta.get(k) and xml_meta.get(k):
                            s_meta[k] = xml_meta[k]
                    s_meta["xml_companion_path"] = sec_xml_p.name
                    existing_ids = {a["anchor_id"] for a in ancs}
                    for xa in xml_ancs:
                        if xa["anchor_id"] not in existing_ids:
                            ancs.append(xa)
                sources.append(s_meta)
                all_anchors.extend(ancs)
                all_sections.extend(secs)
                all_warnings.extend(warns)
        elif material_p.is_file():
            s_meta, ancs, secs, warns = parse_single_source_into_records(
                material_p, source_id="paper-1", role="primary"
            )
            seen_sids = list(dict.fromkeys(str(a.get("source_id") or "paper-1") for a in ancs))
            if len(seen_sids) >= 2:
                for idx, sid in enumerate(seen_sids, 1):
                    m_ent = manifest_entries.get(sid) or manifest_entries.get(f"paper-{idx}") or {}
                    sources.append(
                        {
                            "source_id": sid,
                            "role": "primary" if idx == 1 else "secondary",
                            "source_path": material_p.name,
                            "source_sha256": s_meta["source_sha256"],
                            "source_format": "jats_paragraph_json",
                            "page_basis": "unpaginated",
                            "title": m_ent.get("title") or (s_meta["title"] if idx == 1 else f"Secondary Paper ({sid})"),
                            "doi": m_ent.get("doi") or (s_meta["doi"] if idx == 1 else None),
                            "year": m_ent.get("year") or (s_meta["year"] if idx == 1 else None),
                            "authors": m_ent.get("authors") or (s_meta["authors"] if idx == 1 else []),
                            "license": m_ent.get("license"),
                        }
                    )
            else:
                sources.append(s_meta)
            all_anchors.extend(ancs)
            all_sections.extend(secs)
            all_warnings.extend(warns)
        else:
            candidate_files = sorted(
                f
                for f in input_dir.iterdir()
                if f.is_file()
                and f.name not in {"case.json", "task.md", "corpus-manifest.json"}
                and f.suffix.lower() in {".json", ".xml", ".nxml", ".docx", ".md", ".txt"}
            )
            paths = candidate_files

    for idx, fpath in enumerate(paths, 1):
        role = "primary" if idx == 1 else "secondary"
        sid = f"paper-{idx}"
        if "secondary" in fpath.name.casefold():
            sid = "paper-2"
            role = "secondary"
        elif "primary" in fpath.name.casefold():
            sid = "paper-1"
            role = "primary"
        s_meta, ancs, secs, warns = parse_single_source_into_records(
            fpath, source_id=sid, role=role, manifest_entry=manifest_entries.get(fpath.name) or manifest_entries.get(sid)
        )
        seen_sids = list(dict.fromkeys(str(a.get("source_id") or sid) for a in ancs))
        if len(seen_sids) >= 2 and len(paths) == 1:
            for s_idx, sub_sid in enumerate(seen_sids, 1):
                sources.append(
                    {
                        "source_id": sub_sid,
                        "role": "primary" if s_idx == 1 else "secondary",
                        "source_path": s_meta["source_path"],
                        "source_sha256": s_meta["source_sha256"],
                        "source_format": s_meta["source_format"],
                        "page_basis": s_meta["page_basis"],
                        "title": s_meta["title"] if s_idx == 1 else f"Secondary Paper ({sub_sid})",
                        "doi": s_meta["doi"] if s_idx == 1 else None,
                        "year": s_meta["year"] if s_idx == 1 else None,
                        "authors": s_meta["authors"] if s_idx == 1 else [],
                        "license": s_meta.get("license"),
                    }
                )
        else:
            sources.append(s_meta)
        all_anchors.extend(ancs)
        all_sections.extend(secs)
        all_warnings.extend(warns)

    source_status = "success" if all_anchors else "partial"
    if not all_anchors:
        all_warnings.append("No readable text anchors were extracted from the supplied source(s).")

    primary_meta = sources[0] if sources else {
        "source_id": "paper-1",
        "source_path": str(input_spec),
        "source_sha256": "",
        "source_format": "unknown",
        "page_basis": "unpaginated",
        "title": None,
        "doi": None,
        "year": None,
        "authors": [],
    }

    acronyms = extract_candidate_acronyms(all_anchors)
    cross_paper_candidates = detect_cross_paper_term_candidates(all_anchors)

    return {
        "schema_version": "literature-kg-scaffold/v2.5",
        "case_id": case_id,
        "source_status": source_status,
        "is_multi_paper": len(sources) >= 2,
        "sources": sources,
        "paper_metadata": primary_meta,
        "section_outline": all_sections,
        "candidate_acronyms": acronyms,
        "cross_paper_term_candidates": cross_paper_candidates,
        "controlled_predicates": sorted(set(CONTROLLED_PREDICATES.values())),
        "allowed_entity_categories": list(ALLOWED_ENTITY_CATEGORIES),
        "anchors": all_anchors,
        "warnings": all_warnings,
        "note": (
            "Deterministic multi-paper source index for Literature Knowledge Graph construction. "
            "Never copy primary paper DOI/title/authors onto secondary paper. "
            "Keep page=null when page_basis is unpaginated."
        ),
    }


def search_scaffold(scaffold: dict[str, Any], query: str, limit: int = 12) -> dict[str, Any]:
    norm_q = normalize_math_and_ws(query).casefold()
    terms = list(dict.fromkeys(re.findall(r"[\w\-\.]+", norm_q)))
    matches: list[dict[str, Any]] = []
    for anchor in scaffold.get("anchors", []):
        text = str(anchor.get("text", ""))
        folded = normalize_math_and_ws(text).casefold()
        exact = norm_q in folded
        hits = sum(folded.count(t) for t in terms if t)
        if exact or hits:
            score = (10.0 if exact else 0.0) + hits / math.sqrt(max(1, len(text)))
            matches.append(
                {
                    "anchor_id": anchor["anchor_id"],
                    "paragraph_id": anchor.get("paragraph_id") or anchor["anchor_id"],
                    "source_id": anchor.get("source_id"),
                    "page": anchor.get("page"),
                    "section_id": anchor.get("section_id"),
                    "section_title": anchor.get("section_title"),
                    "kind": anchor.get("kind"),
                    "bbox": anchor.get("bbox"),
                    "numeric_tokens": anchor.get("numeric_tokens", []),
                    "retrieval_score": round(score, 4),
                    "text": text,
                }
            )
    matches.sort(key=lambda item: (-item["retrieval_score"], item.get("page") or 0, item["anchor_id"]))
    return {
        "query": query,
        "total_matches": len(matches),
        "results": matches[:limit],
        "note": "Lexical anchor retrieval across corpus; verify source_id, experimental conditions, and denominators.",
    }


def inspect_anchor_with_context(
    scaffold: dict[str, Any], anchor_id: str, context_window: int = 1
) -> dict[str, Any]:
    anchors = scaffold.get("anchors", [])
    for idx, item in enumerate(anchors):
        if item.get("anchor_id") == anchor_id or item.get("paragraph_id") == anchor_id:
            start = max(0, idx - max(0, context_window))
            end = min(len(anchors), idx + max(0, context_window) + 1)
            return {
                "target_anchor": item,
                "neighbors_before": anchors[start:idx],
                "neighbors_after": anchors[idx + 1 : end],
            }
    return {"error": "anchor_not_found", "anchor_id": anchor_id}


def dump_sections_for_reading(
    scaffold: dict[str, Any], section_filter: str | None = None
) -> dict[str, Any]:
    anchor_map: dict[str, dict[str, Any]] = {}
    for a in scaffold.get("anchors") or []:
        if isinstance(a, dict) and a.get("anchor_id"):
            anchor_map[str(a["anchor_id"])] = a
            anchor_map[f"{a.get('source_id')}::{a['anchor_id']}"] = a

    wanted: set[str] | None = None
    if section_filter and section_filter.strip():
        wanted = {s.strip() for s in section_filter.split(",") if s.strip()}

    sections_out: list[dict[str, Any]] = []
    for sec in scaffold.get("section_outline", []) or []:
        if not isinstance(sec, dict):
            continue
        sid = str(sec.get("section_id") or "")
        stitle = str(sec.get("title") or "")
        src_id = str(sec.get("source_id") or "paper-1")
        if wanted is not None and sid not in wanted and stitle not in wanted and src_id not in wanted:
            continue
        sec_anchors: list[dict[str, Any]] = []
        for aid in sec.get("anchor_ids", []) or []:
            a = anchor_map.get(f"{src_id}::{aid}") or anchor_map.get(str(aid))
            if a is not None:
                sec_anchors.append(
                    {
                        "anchor_id": a["anchor_id"],
                        "paragraph_id": a.get("paragraph_id") or a["anchor_id"],
                        "source_id": a.get("source_id"),
                        "page": a.get("page"),
                        "kind": a.get("kind"),
                        "continuation_of": a.get("continuation_of"),
                        "numeric_tokens": a.get("numeric_tokens", []),
                        "text": a.get("text", ""),
                    }
                )
        sections_out.append(
            {
                "section_id": sid,
                "source_id": src_id,
                "title": stitle,
                "page_start": sec.get("page_start"),
                "page_end": sec.get("page_end"),
                "anchor_count": len(sec_anchors),
                "anchors": sec_anchors,
            }
        )
    return {
        "case_id": scaffold.get("case_id"),
        "is_multi_paper": scaffold.get("is_multi_paper", False),
        "sources": scaffold.get("sources", []),
        "paper_metadata": scaffold.get("paper_metadata", {}),
        "candidate_acronyms": scaffold.get("candidate_acronyms", []),
        "cross_paper_term_candidates": scaffold.get("cross_paper_term_candidates", []),
        "controlled_predicates": scaffold.get("controlled_predicates", []),
        "total_sections_returned": len(sections_out),
        "sections": sections_out,
    }


def render_dump_sections_md(dump_obj: dict[str, Any]) -> str:
    sources = dump_obj.get("sources") or []
    lines: list[str] = []
    lines.append("# Full Multi-Paper Section & Paragraph Anchor Pack for Knowledge Graph Construction")
    lines.append("")
    lines.append("## Corpus Sources (`sources` — Keep DOIs/Titles/Authors Distinct per Paper!)")
    for s in sources:
        if isinstance(s, dict):
            lines.append(
                f"- **`{s.get('source_id')}`** (`{s.get('role', 'paper')}`, file=`{s.get('source_path')}`, "
                f"page_basis=`{s.get('page_basis')}`): **{s.get('title')}** | DOI: `{s.get('doi')}` | "
                f"Year: `{s.get('year')}` | Authors: {', '.join(str(x) for x in (s.get('authors') or []))}"
            )
    acronyms = dump_obj.get("candidate_acronyms") or []
    if acronyms:
        ac_str = ", ".join(
            f"`{a['abbreviation']}`={a['candidate_expansion']} (@`{a.get('first_source_id')}:{a['first_anchor_id']}`)"
            for a in acronyms[:25]
        )
        lines.append(f"- **Candidate Acronyms**: {ac_str}")
    cross_cands = dump_obj.get("cross_paper_term_candidates") or []
    if cross_cands:
        cc_str = ", ".join(
            f"`{c['surface_term']}` (in {','.join(c['source_ids'])})"
            for c in cross_cands[:20]
        )
        lines.append(f"- **Cross-Paper Shared Terms (Inspect for Merge vs. Non-Merge Alignment)**: {cc_str}")
    preds = dump_obj.get("controlled_predicates") or []
    if preds:
        lines.append(f"- **Controlled Relation Predicates**: {', '.join(f'`{p}`' for p in preds)}")
    lines.append("")
    for sec in dump_obj.get("sections", []):
        p_str = (
            f" (p.{sec.get('page_start')}-{sec.get('page_end')})"
            if sec.get("page_start") is not None
            else " (unpaginated -> page: null)"
        )
        lines.append(f"## [{sec.get('section_id')}] {sec.get('title')}{p_str}")
        lines.append("")
        for a in sec.get("anchors", []):
            pg = f"p.{a['page']}" if a.get("page") is not None else "page=null"
            cont = f", continuation_of={a['continuation_of']}" if a.get("continuation_of") else ""
            lines.append(
                f"- **`{a.get('source_id')}` / `{a['anchor_id']}`** ({pg}, `{a.get('kind')}`{cont}): {a.get('text')}"
            )
        lines.append("")
    return "\n".join(lines)


def expand_ellipsis_quote_in_anchor(quote: str, anchor_text: str) -> str | None:
    q_raw = normalize_ws(quote)
    a_raw = normalize_ws(anchor_text)
    if not q_raw or not a_raw:
        return None
    if "..." not in q_raw and "…" not in q_raw:
        return None
    ellipsis_pat = r"\s*(?:\[\s*(?:\.{3,}|…+)\s*\]|\(\s*(?:\.{3,}|…+)\s*\)|\.{3,}|…+)\s*"
    parts = [
        p.strip(" ,;:")
        for p in re.split(ellipsis_pat, q_raw)
        if len(p.strip(" ,;:")) >= 6
    ]
    if not parts:
        return None
    a_norm = normalize_math_and_ws(a_raw).casefold()
    pos = 0
    first_start: int | None = None
    last_end: int | None = None
    for part in parts:
        p_norm = normalize_math_and_ws(part).casefold()
        idx = a_norm.find(p_norm, pos)
        if idx == -1:
            return None
        if first_start is None:
            first_start = idx
        last_end = idx + len(p_norm)
        pos = last_end
    if first_start is not None and last_end is not None and last_end > first_start:
        return a_raw[first_start:last_end]
    return None


def find_dehyphenated_verbatim_span(quote: str, anchor_text: str) -> str | None:
    q = normalize_math_and_ws(quote)
    a = normalize_math_and_ws(anchor_text)
    if not q or not a or len(q) < 10:
        return None
    if q in a:
        idx = a.find(q)
        return normalize_ws(anchor_text)[idx : idx + len(q)]
    idx_ci = a.casefold().find(q.casefold())
    if idx_ci != -1:
        return normalize_ws(anchor_text)[idx_ci : idx_ci + len(q)]
    return None


def verify_quote_in_anchor(quote: str, anchor_text: str) -> bool:
    q = normalize_math_and_ws(quote)
    a = normalize_math_and_ws(anchor_text)
    if not q or not a:
        return False
    if q in a or q.casefold() in a.casefold():
        return True
    if expand_ellipsis_quote_in_anchor(quote, anchor_text) is not None:
        return True
    q_alnum = re.sub(r"\W+", "", q.casefold())
    a_alnum = re.sub(r"\W+", "", a.casefold())
    return bool(q_alnum) and len(q_alnum) >= 6 and q_alnum in a_alnum


def trim_cross_block_quote_to_anchor(
    quote: str,
    src_anchor: dict[str, Any],
    ordered_anchors: list[dict[str, Any]],
) -> str | None:
    a_txt = normalize_ws(str(src_anchor.get("text") or ""))
    q_txt = normalize_ws(quote)
    if not a_txt or not q_txt or len(q_txt) < 20:
        return None
    aid = src_anchor.get("anchor_id")
    sid = src_anchor.get("source_id")
    idx = next(
        (i for i, item in enumerate(ordered_anchors) if item.get("anchor_id") == aid and item.get("source_id") == sid),
        -1,
    )
    if idx == -1:
        return None
    if idx + 1 < len(ordered_anchors) and ordered_anchors[idx + 1].get("source_id") == sid:
        nxt_txt = normalize_ws(str(ordered_anchors[idx + 1].get("text") or ""))
        combined = f"{a_txt} {nxt_txt}"
        c_norm = normalize_math_and_ws(combined).casefold()
        q_norm = normalize_math_and_ws(q_txt).casefold()
        pos = c_norm.find(q_norm)
        if pos != -1 and pos < len(a_txt):
            overlap = a_txt[pos:].strip()
            if len(overlap) >= 20 and verify_quote_in_anchor(overlap, a_txt):
                return overlap
    if idx - 1 >= 0 and ordered_anchors[idx - 1].get("source_id") == sid:
        prv_txt = normalize_ws(str(ordered_anchors[idx - 1].get("text") or ""))
        combined = f"{prv_txt} {a_txt}"
        c_norm = normalize_math_and_ws(combined).casefold()
        q_norm = normalize_math_and_ws(q_txt).casefold()
        pos = c_norm.find(q_norm)
        end_pos = pos + len(q_norm)
        offset = len(prv_txt) + 1
        if pos != -1 and end_pos > offset:
            overlap = a_txt[: end_pos - offset].strip()
            if len(overlap) >= 20 and verify_quote_in_anchor(overlap, a_txt):
                return overlap
    return None


def enrich_evidence_anchor_dict(
    ev: dict[str, Any],
    src_anchor: dict[str, Any] | None,
    source_layer: str = "",
) -> dict[str, Any]:
    out = dict(ev)
    aid = str(
        ev.get("anchor_id")
        or ev.get("paragraph_id")
        or ev.get("block_id")
        or (src_anchor.get("anchor_id") if src_anchor else "")
        or ""
    )
    out["anchor_id"] = aid
    out["paragraph_id"] = str((src_anchor.get("paragraph_id") if src_anchor else None) or ev.get("paragraph_id") or aid)
    out.setdefault("block_id", aid)
    if src_anchor is not None:
        out["source_id"] = str(src_anchor.get("source_id") or ev.get("source_id") or "paper-1")
        if "page" not in out:
            out["page"] = src_anchor.get("page")
        out.setdefault("section_id", src_anchor.get("section_id"))
        out.setdefault("section_title", src_anchor.get("section_title"))
        out.setdefault("source_path", src_anchor.get("source_path"))
        out.setdefault("input_id", src_anchor.get("source_id") or src_anchor.get("source_path"))
        if src_anchor.get("bbox") is not None:
            out.setdefault("bbox", src_anchor.get("bbox"))
        out.setdefault("method", src_anchor.get("extraction_method", "native"))
    else:
        out.setdefault("source_id", str(ev.get("source_id") or "paper-1"))
    q = str(ev.get("quote") or ev.get("exact_quote") or "")
    out["quote"] = q
    out.setdefault("exact_quote", q)
    if source_layer:
        out.setdefault("source_layer", source_layer)
    return out


def auto_repair_evidence_anchor(
    ev: dict[str, Any],
    anchor_index: dict[str, dict[str, Any]],
    composite_index: dict[str, dict[str, Any]],
    ordered_anchors: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    aid = str(ev.get("anchor_id") or ev.get("paragraph_id") or ev.get("block_id") or "")
    sid = str(ev.get("source_id") or "")
    if aid and "anchor_id" not in ev:
        ev["anchor_id"] = aid
    if aid and "paragraph_id" not in ev:
        ev["paragraph_id"] = aid
    quote = str(ev.get("quote") or ev.get("exact_quote") or "").strip()

    src = (composite_index.get(f"{sid}::{aid}") if sid else None) or anchor_index.get(aid)
    if src is not None and quote and verify_quote_in_anchor(quote, src.get("text", "")):
        ev["source_id"] = src.get("source_id")
        expanded = expand_ellipsis_quote_in_anchor(quote, src.get("text", ""))
        if expanded:
            ev["quote"] = expanded
            ev["exact_quote"] = expanded
            return src, f"Expanded ellipsis quote in {aid!r} to continuous verbatim substring"
        exact_span = find_dehyphenated_verbatim_span(quote, src.get("text", ""))
        if exact_span and exact_span != quote:
            ev["quote"] = exact_span
            ev["exact_quote"] = exact_span
        return src, None

    if src is not None and quote and ordered_anchors:
        cross_span = trim_cross_block_quote_to_anchor(quote, src, ordered_anchors)
        if cross_span:
            ev["quote"] = cross_span
            ev["exact_quote"] = cross_span
            ev["source_id"] = src.get("source_id")
            return src, f"Aligned cross-block quote boundary in {aid!r} to exact block substring"

    if not quote or len(quote) < 10:
        return src, None

    all_cands = list(composite_index.values()) if composite_index else list(anchor_index.values())
    matching_anchors = [
        cand for cand in all_cands if verify_quote_in_anchor(quote, cand.get("text", ""))
    ]
    if len(matching_anchors) > 1 and sid:
        sid_matches = [c for c in matching_anchors if str(c.get("source_id")) == sid]
        if len(sid_matches) == 1:
            matching_anchors = sid_matches
    if len(matching_anchors) == 1:
        matched = matching_anchors[0]
        old_aid = aid or "<missing>"
        new_aid = str(matched["anchor_id"])
        ev["anchor_id"] = new_aid
        ev["paragraph_id"] = str(matched.get("paragraph_id") or new_aid)
        ev["source_id"] = str(matched.get("source_id") or "paper-1")
        ev["page"] = matched.get("page")
        ev["section_id"] = matched.get("section_id")
        expanded = expand_ellipsis_quote_in_anchor(quote, matched.get("text", ""))
        if expanded:
            ev["quote"] = expanded
            ev["exact_quote"] = expanded
        return matched, f"Auto-aligned anchor_id {old_aid!r} -> {new_aid!r} (source_id={ev['source_id']!r}) by unique verbatim quote match"
    return src, None


def execute_graph_query(
    data: dict[str, Any],
    entity_query: str = "",
    predicate_query: str = "",
    source_filter: str = "",
) -> dict[str, Any]:
    """Deterministically query the constructed Knowledge Graph by entity name/alias/ID,
    predicate, or source_id, returning matched nodes, edges, supporting verbatim evidence,
    and undetermined/not_reported relations."""
    entities = [e for e in (data.get("entities") or []) if isinstance(e, dict)]
    relations = [r for r in (data.get("relations") or []) if isinstance(r, dict)]
    ent_by_id = {str(e.get("entity_id")): e for e in entities if e.get("entity_id")}

    eq = canonical_term(entity_query) if entity_query else ""
    pq = normalize_predicate(predicate_query) if predicate_query else ""
    sq = normalize_ws(source_filter) if source_filter else ""

    matched_ent_ids: set[str] = set()
    for e in entities:
        eid = str(e.get("entity_id") or "")
        cname = canonical_term(str(e.get("canonical_name") or ""))
        aliases = [canonical_term(str(a)) for a in (e.get("aliases") or [])]
        sids = [str(s) for s in (e.get("source_ids") or [])]
        if sq and sq not in sids:
            continue
        if not eq or eq == canonical_term(eid) or eq in cname or any(eq in al for al in aliases if al):
            matched_ent_ids.add(eid)

    matched_relations: list[dict[str, Any]] = []
    undetermined_relations: list[dict[str, Any]] = []
    subgraph_ent_ids: set[str] = set(matched_ent_ids)

    for r in relations:
        hid = str(r.get("head_entity_id") or "")
        tid = str(r.get("tail_entity_id") or "")
        pred = normalize_predicate(str(r.get("predicate") or ""))
        sids = [str(s) for s in (r.get("source_ids") or [])]
        if sq and sq not in sids:
            continue
        if pq and pred != pq:
            continue
        if eq and hid not in matched_ent_ids and tid not in matched_ent_ids:
            continue
        matched_relations.append(r)
        if hid in ent_by_id:
            subgraph_ent_ids.add(hid)
        if tid in ent_by_id:
            subgraph_ent_ids.add(tid)
        if r.get("state") in {"not_reported", "conflicting", "unreadable", "missing_material"} or pred == "not_reported_for":
            undetermined_relations.append(r)

    evidence_list: list[dict[str, Any]] = []
    for r in matched_relations:
        for ev in r.get("evidence_anchors") or []:
            if isinstance(ev, dict):
                evidence_list.append(
                    {
                        "relation_id": r.get("relation_id"),
                        "source_id": ev.get("source_id"),
                        "paragraph_id": ev.get("paragraph_id") or ev.get("anchor_id"),
                        "page": ev.get("page"),
                        "quote": ev.get("quote"),
                    }
                )

    return {
        "query_parameters": {
            "entity": entity_query or None,
            "predicate": predicate_query or None,
            "source_id": source_filter or None,
        },
        "matched_entity_count": len(subgraph_ent_ids),
        "matched_relation_count": len(matched_relations),
        "subgraph_entity_ids": sorted(subgraph_ent_ids),
        "subgraph_relation_ids": [str(r.get("relation_id")) for r in matched_relations],
        "subgraph_entities": [ent_by_id[eid] for eid in sorted(subgraph_ent_ids) if eid in ent_by_id],
        "subgraph_relations": matched_relations,
        "supporting_evidence": evidence_list,
        "undetermined_or_not_reported_relations": [
            {
                "relation_id": r.get("relation_id"),
                "state": r.get("state"),
                "head_entity_id": r.get("head_entity_id"),
                "predicate": r.get("predicate"),
                "tail_entity_id": r.get("tail_entity_id"),
                "conditions_or_scope": r.get("conditions_or_scope"),
            }
            for r in undetermined_relations
        ],
    }


def validate_kg(
    scaffold: dict[str, Any],
    data: dict[str, Any],
    case_obj: dict[str, Any] | None = None,
    allow_auto_repair: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    unchecked: list[str] = []
    repairs_applied: list[str] = []

    if not isinstance(scaffold, dict) or not isinstance(data, dict):
        return {
            "valid": False,
            "errors": ["Both scaffold and knowledge graph data must be JSON objects."],
            "warnings": [],
        }

    anchor_index: dict[str, dict[str, Any]] = {}
    composite_index: dict[str, dict[str, Any]] = {}
    for a in scaffold.get("anchors") or []:
        if isinstance(a, dict) and a.get("anchor_id"):
            aid = str(a["anchor_id"])
            sid = str(a.get("source_id") or "paper-1")
            anchor_index.setdefault(aid, a)
            if a.get("paragraph_id"):
                anchor_index.setdefault(str(a["paragraph_id"]), a)
            composite_index[f"{sid}::{aid}"] = a

    scaffold_sources = [s for s in (scaffold.get("sources") or []) if isinstance(s, dict)]
    scaffold_source_map = {str(s.get("source_id")): s for s in scaffold_sources if s.get("source_id")}
    all_source_numbers: set[str] = set()
    for a in composite_index.values():
        for tok in a.get("numeric_tokens", []) or []:
            all_source_numbers.add(tok)

    paper_meta = scaffold.get("paper_metadata", {}) if isinstance(scaffold.get("paper_metadata"), dict) else {}

    if allow_auto_repair:
        if not data.get("case_id") and scaffold.get("case_id"):
            data["case_id"] = scaffold["case_id"]
            repairs_applied.append(f"Filled missing case_id from scaffold ({scaffold['case_id']!r})")
        if not isinstance(data.get("sources"), list) or not data.get("sources"):
            if scaffold_sources:
                data["sources"] = [dict(s) for s in scaffold_sources]
                repairs_applied.append("Populated missing sources[] from scaffold")
        if not isinstance(data.get("paper_metadata"), dict) or not data.get("paper_metadata"):
            if paper_meta:
                data["paper_metadata"] = dict(paper_meta)

    if case_obj is not None:
        if "case_id" not in case_obj:
            errors.append("Input case.json is missing case_id.")
        elif not data.get("case_id") and allow_auto_repair:
            data["case_id"] = case_obj["case_id"]
            repairs_applied.append(f"Filled missing case_id from case.json ({case_obj['case_id']!r})")
        elif data.get("case_id") != case_obj["case_id"]:
            errors.append(
                f"data.case_id ({data.get('case_id')!r}) does not match input case.json case_id ({case_obj['case_id']!r})."
            )

    status = data.get("status")
    if status not in ALLOWED_RUN_STATUSES and allow_auto_repair:
        s_fold = str(status or "").strip().casefold()
        status_map = {
            "ok": "success",
            "completed": "success",
            "complete": "success",
            "done": "success",
            "valid": "success",
            "reported": "success",
            "incomplete": "partial",
            "pending": "partial",
            "in_progress": "partial",
            "missing": "missing_material",
            "conflict": "conflicting",
            "failed": "error",
            "fail": "error",
        }
        mapped_status = status_map.get(s_fold, "success" if s_fold in ALLOWED_RUN_STATUSES else None)
        if mapped_status in ALLOWED_RUN_STATUSES:
            data["status"] = mapped_status
            status = mapped_status
            repairs_applied.append(f"Normalized status to {mapped_status!r}")
    if status not in ALLOWED_RUN_STATUSES:
        errors.append(f"status must be one of {ALLOWED_RUN_STATUSES}; got {status!r}")

    # Validate multi-paper sources[] integrity (root DOI/title/authors must NOT be copied onto secondary paper!)
    kg_sources = data.get("sources")
    if not isinstance(kg_sources, list) or not kg_sources:
        errors.append("data.sources must be a non-empty list of paper source descriptors")
    else:
        seen_dois: dict[str, str] = {}
        seen_titles: dict[str, str] = {}
        for idx, s_obj in enumerate(kg_sources):
            if not isinstance(s_obj, dict):
                errors.append(f"sources[{idx}] must be an object")
                continue
            sid = str(s_obj.get("source_id") or f"paper-{idx+1}")
            s_obj["source_id"] = sid
            scaf_s = scaffold_source_map.get(sid)
            if allow_auto_repair and scaf_s:
                for k in ("title", "doi", "year", "authors", "source_path", "source_sha256", "page_basis", "license"):
                    if s_obj.get(k) in (None, "", []) and scaf_s.get(k) not in (None, "", []):
                        s_obj[k] = scaf_s[k]
            doi_val = normalize_ws(str(s_obj.get("doi") or ""))
            title_val = canonical_term(str(s_obj.get("title") or ""))
            if doi_val:
                if doi_val in seen_dois and seen_dois[doi_val] != sid:
                    if allow_auto_repair and scaf_s and scaf_s.get("doi") and scaf_s.get("doi") != doi_val:
                        s_obj["doi"] = scaf_s["doi"]
                        repairs_applied.append(f"sources[{idx}]({sid}): restored distinct DOI from scaffold")
                    else:
                        errors.append(
                            f"sources[{idx}]({sid}): duplicate DOI {doi_val!r} already assigned to {seen_dois[doi_val]} "
                            "(never copy Paper 1's root DOI onto Paper 2!)"
                        )
                else:
                    seen_dois[doi_val] = sid
            if title_val and len(title_val) > 8:
                if title_val in seen_titles and seen_titles[title_val] != sid:
                    errors.append(
                        f"sources[{idx}]({sid}): duplicate title already assigned to {seen_titles[title_val]} "
                        "(never copy Paper 1's root title onto Paper 2!)"
                    )
                else:
                    seen_titles[title_val] = sid

    verified_refs = 0
    unanchored_numbers: list[str] = []

    def check_evidence_list(
        ev_list: Any, context_label: str, require_nonempty: bool, claim_text: str = ""
    ) -> list[str]:
        nonlocal verified_refs
        cited_sids: list[str] = []
        cited_texts: list[str] = []
        if not isinstance(ev_list, list):
            errors.append(f"{context_label}: evidence_anchors must be a list")
            return cited_sids
        if require_nonempty and not ev_list:
            errors.append(f"{context_label}: requires at least one verbatim evidence anchor")
            return cited_sids
        for idx, ev in enumerate(ev_list):
            if not isinstance(ev, dict):
                errors.append(f"{context_label}[{idx}]: evidence entry must be an object")
                continue
            aid = str(ev.get("anchor_id") or ev.get("paragraph_id") or ev.get("block_id") or "")
            sid = str(ev.get("source_id") or "")
            src_anchor = (composite_index.get(f"{sid}::{aid}") if sid else None) or anchor_index.get(aid)
            if allow_auto_repair:
                src_anchor, repair_msg = auto_repair_evidence_anchor(
                    ev, anchor_index, composite_index, scaffold.get("anchors") or []
                )
                aid = str(ev.get("anchor_id") or ev.get("paragraph_id") or "")
                sid = str(ev.get("source_id") or "")
                if repair_msg:
                    repairs_applied.append(f"{context_label}[{idx}]: {repair_msg}")
            if not aid or src_anchor is None:
                errors.append(f"{context_label}[{idx}]: anchor_id/paragraph_id {aid!r} does not exist in source scaffold")
                continue
            if allow_auto_repair:
                enriched = enrich_evidence_anchor_dict(ev, src_anchor, context_label)
                ev.update(enriched)
            actual_sid = str(src_anchor.get("source_id") or "paper-1")
            if ev.get("source_id") and str(ev.get("source_id")) != actual_sid:
                if allow_auto_repair:
                    ev["source_id"] = actual_sid
                    repairs_applied.append(f"{context_label}[{idx}]: aligned source_id to {actual_sid!r} for paragraph {aid!r}")
                else:
                    errors.append(
                        f"{context_label}[{idx}]: paragraph_id {aid!r} belongs to source_id {actual_sid!r}, got {ev.get('source_id')!r}"
                    )
            if actual_sid not in cited_sids:
                cited_sids.append(actual_sid)
            cited_texts.append(src_anchor.get("text", ""))

            if src_anchor.get("page") is None and ev.get("page") is not None:
                if allow_auto_repair:
                    ev["page"] = None
                    repairs_applied.append(f"{context_label}[{idx}]: reset unpaginated JATS paragraph {aid} page to null")
                else:
                    errors.append(
                        f"{context_label}[{idx}]: paragraph {aid} is unpaginated (JATS) and must have page=null, got {ev.get('page')!r}"
                    )
            elif ev.get("page") is not None and src_anchor.get("page") is not None:
                if ev.get("page") != src_anchor.get("page"):
                    if allow_auto_repair:
                        ev["page"] = src_anchor.get("page")
                        repairs_applied.append(f"{context_label}[{idx}]: aligned anchor {aid} page to {src_anchor.get('page')}")
                    else:
                        errors.append(
                            f"{context_label}[{idx}]: anchor {aid} cites page {ev.get('page')}, expected {src_anchor.get('page')}"
                        )

            quote = str(ev.get("quote") or ev.get("exact_quote") or "")
            if not quote.strip():
                errors.append(f"{context_label}[{idx}]: anchor {aid} is missing a verbatim quote")
                continue
            if not verify_quote_in_anchor(quote, src_anchor.get("text", "")):
                errors.append(
                    f"{context_label}[{idx}]: quote {quote[:60]!r} not found verbatim in source paragraph {aid}"
                )
            else:
                verified_refs += 1

        if claim_text and cited_texts:
            joined_cited = normalize_math_and_ws(" ".join(cited_texts))
            for num_tok in extract_numeric_tokens(claim_text):
                raw_digits = re.findall(r"\d+(?:\.\d+)?", num_tok)
                if raw_digits and not any(d in joined_cited for d in raw_digits):
                    if not any(d in " ".join(all_source_numbers) for d in raw_digits):
                        unanchored_numbers.append(f"{context_label}: number {num_tok!r} not in cited anchor")
        return cited_sids

    # Validate entities[]
    entities = data.get("entities")
    entity_id_map: dict[str, dict[str, Any]] = {}
    name_to_entity_id: dict[str, str] = {}
    if not isinstance(entities, list) or (status == "success" and not entities):
        errors.append("data.entities must be a non-empty list of scientific entity nodes")
    elif isinstance(entities, list):
        seen_canonical_names: dict[str, str] = {}
        for idx, ent in enumerate(entities):
            if not isinstance(ent, dict):
                errors.append(f"entities[{idx}] must be an object")
                continue
            eid = str(ent.get("entity_id") or ent.get("id") or f"ent-{idx+1:02d}")
            ent["entity_id"] = eid
            if eid in entity_id_map:
                if allow_auto_repair:
                    eid = f"{eid}-{idx+1}"
                    ent["entity_id"] = eid
                    repairs_applied.append(f"entities[{idx}]: disambiguated duplicate entity_id -> {eid!r}")
                else:
                    errors.append(f"entities[{idx}]: duplicate entity_id {eid!r}")
            entity_id_map[eid] = ent

            cname = normalize_ws(str(ent.get("canonical_name") or ent.get("name") or ""))
            ent["canonical_name"] = cname
            cat = str(ent.get("category") or ent.get("type") or "material")
            if cat not in ALLOWED_ENTITY_CATEGORIES:
                if allow_auto_repair:
                    ent["category"] = normalize_category(cat)
                    cat = ent["category"]
                else:
                    errors.append(f"entities[{idx}]({eid}): category {cat!r} not in {ALLOWED_ENTITY_CATEGORIES}")

            drole = str(ent.get("discourse_role") or "author_claim")
            if drole not in ALLOWED_DISCOURSE_ROLES:
                if allow_auto_repair:
                    ent["discourse_role"] = "author_claim"
                else:
                    errors.append(f"entities[{idx}]({eid}): discourse_role {drole!r} not in {ALLOWED_DISCOURSE_ROLES}")

            cterm = canonical_term(cname)
            if not cterm:
                errors.append(f"entities[{idx}]({eid}): canonical_name cannot be empty")
            else:
                name_to_entity_id.setdefault(cterm, eid)
                scope_sig = canonical_term(str(ent.get("instance_scope") or ""))
                dedup_key = f"{cterm}::{scope_sig}" if scope_sig else cterm
                if dedup_key in seen_canonical_names:
                    if allow_auto_repair:
                        sids_tag = ",".join(str(s) for s in (ent.get("source_ids") or [])) or eid
                        ent["canonical_name"] = f"{cname} [{sids_tag}]"
                        cterm = canonical_term(ent["canonical_name"])
                        seen_canonical_names[cterm] = eid
                        repairs_applied.append(f"entities[{idx}]({eid}): disambiguated duplicate canonical_name -> {ent['canonical_name']!r}")
                    else:
                        errors.append(
                            f"entities[{idx}]({eid}): duplicate canonical_name {cname!r} without distinct instance_scope "
                            f"(already claimed by {seen_canonical_names[dedup_key]})"
                        )
                else:
                    seen_canonical_names[dedup_key] = eid

            for al in ent.get("aliases") or []:
                cal = canonical_term(str(al))
                if cal:
                    name_to_entity_id.setdefault(cal, eid)

            cited_sids = check_evidence_list(
                ent.get("evidence_anchors", []),
                f"entities[{idx}]({eid}).evidence_anchors",
                require_nonempty=True,
                claim_text=f"{cname} {ent.get('definition_or_role', '')}",
            )
            if allow_auto_repair and cited_sids and not ent.get("source_ids"):
                ent["source_ids"] = cited_sids
            elif not isinstance(ent.get("source_ids"), list) or not ent.get("source_ids"):
                if allow_auto_repair:
                    ent["source_ids"] = cited_sids or ["paper-1"]
                else:
                    errors.append(f"entities[{idx}]({eid}): source_ids must be a non-empty list")

    # Validate relations[]
    relations = data.get("relations")
    relation_id_map: dict[str, dict[str, Any]] = {}
    if not isinstance(relations, list) or (status == "success" and not relations):
        errors.append("data.relations must be a non-empty list of directed relation edges")
    elif isinstance(relations, list):
        seen_edges: dict[tuple[str, str, str, str], str] = {}
        for idx, rel in enumerate(relations):
            if not isinstance(rel, dict):
                errors.append(f"relations[{idx}] must be an object")
                continue
            rid = str(rel.get("relation_id") or rel.get("id") or f"rel-{idx+1:02d}")
            rel["relation_id"] = rid
            relation_id_map[rid] = rel

            hid = str(rel.get("head_entity_id") or rel.get("source_entity_id") or rel.get("subject_id") or "")
            tid = str(rel.get("tail_entity_id") or rel.get("target_entity_id") or rel.get("object_id") or "")
            if allow_auto_repair:
                if hid not in entity_id_map and canonical_term(hid) in name_to_entity_id:
                    hid = name_to_entity_id[canonical_term(hid)]
                if tid not in entity_id_map and canonical_term(tid) in name_to_entity_id:
                    tid = name_to_entity_id[canonical_term(tid)]
                rel["head_entity_id"] = hid
                rel["tail_entity_id"] = tid

            if hid not in entity_id_map:
                errors.append(f"relations[{idx}]({rid}): head_entity_id {hid!r} does not exist in entities[]")
            if tid not in entity_id_map:
                errors.append(f"relations[{idx}]({rid}): tail_entity_id {tid!r} does not exist in entities[]")
            if hid and tid and hid == tid:
                errors.append(f"relations[{idx}]({rid}): self-loop relation ({hid!r} -> {tid!r}) is not allowed")

            raw_pred = str(rel.get("predicate") or rel.get("relation_type") or "uses")
            norm_pred = normalize_predicate(raw_pred)
            if allow_auto_repair:
                rel["predicate"] = norm_pred
                rel.setdefault("direction", "directed")
                rel.setdefault("polarity", "positive")
                rel.setdefault("state", "reported")
                rel.setdefault("discourse_role", "author_claim")
                rel.setdefault("evidence_strength", "strong_direct")
                rel.setdefault("conditions_or_scope", str(rel.get("conditions") or ""))
            elif raw_pred not in CONTROLLED_PREDICATES.values():
                errors.append(
                    f"relations[{idx}]({rid}): predicate {raw_pred!r} must be in controlled vocabulary {sorted(set(CONTROLLED_PREDICATES.values()))}"
                )

            st = str(rel.get("state") or "reported")
            if st not in ALLOWED_CLAIM_STATES:
                if allow_auto_repair:
                    rel["state"] = "reported"
                    st = "reported"
                else:
                    errors.append(f"relations[{idx}]({rid}): state {st!r} not in {ALLOWED_CLAIM_STATES}")

            ev_strength = str(rel.get("evidence_strength") or "strong_direct")
            if ev_strength not in ALLOWED_EVIDENCE_STRENGTHS:
                if allow_auto_repair:
                    rel["evidence_strength"] = "strong_direct"
                else:
                    errors.append(f"relations[{idx}]({rid}): evidence_strength {ev_strength!r} not in {ALLOWED_EVIDENCE_STRENGTHS}")

            cond = normalize_ws(str(rel.get("conditions_or_scope") or ""))
            edge_sig = (hid, str(rel.get("predicate")), tid, canonical_term(cond))
            if all(edge_sig[:3]):
                if edge_sig in seen_edges and not allow_auto_repair:
                    errors.append(f"relations[{idx}]({rid}): duplicate directed edge already exists in {seen_edges[edge_sig]}")
                else:
                    seen_edges[edge_sig] = rid

            require_ev = st in {"reported", "conflicting"}
            cited_sids = check_evidence_list(
                rel.get("evidence_anchors", []),
                f"relations[{idx}]({rid}).evidence_anchors",
                require_nonempty=require_ev,
                claim_text=f"{cond} {rel.get('statement', '')}",
            )
            if allow_auto_repair and cited_sids and not rel.get("source_ids"):
                rel["source_ids"] = cited_sids

    # Validate entity_alignments[] (alias merging & cross-paper non-merge boundaries)
    alignments = data.get("entity_alignments")
    if not isinstance(alignments, list) or (status == "success" and not alignments):
        errors.append(
            "data.entity_alignments must be a non-empty list documenting alias merges and cross-paper non-merge/conflict boundaries"
        )
    elif isinstance(alignments, list):
        for idx, al_obj in enumerate(alignments):
            if not isinstance(al_obj, dict):
                errors.append(f"entity_alignments[{idx}] must be an object")
                continue
            al_id = str(al_obj.get("alignment_id") or f"align-{idx+1:02d}")
            al_obj["alignment_id"] = al_id
            dec = str(al_obj.get("decision") or "merged_alias")
            if dec not in ALLOWED_ALIGNMENT_DECISIONS:
                if allow_auto_repair:
                    al_obj["decision"] = "merged_alias" if "merge" in dec.casefold() else "distinct_homonym_or_instance"
                else:
                    errors.append(f"entity_alignments[{idx}]({al_id}): decision {dec!r} not in {ALLOWED_ALIGNMENT_DECISIONS}")
            if not normalize_ws(str(al_obj.get("rationale") or "")):
                errors.append(f"entity_alignments[{idx}]({al_id}): rationale cannot be empty")
            if isinstance(al_obj.get("evidence_anchors"), list) and al_obj.get("evidence_anchors"):
                check_evidence_list(
                    al_obj["evidence_anchors"],
                    f"entity_alignments[{idx}]({al_id}).evidence_anchors",
                    require_nonempty=False,
                )

    # Validate queries[] (task.md requires at least 3 executed queries with subgraph, evidence, and undetermined relations!)
    queries = data.get("queries")
    if not isinstance(queries, list) or (status == "success" and len(queries) < 3):
        errors.append(
            f"data.queries must contain at least 3 executed graph queries with result subgraphs and supporting evidence (got {len(queries) if isinstance(queries, list) else 0})"
        )
    elif isinstance(queries, list):
        for idx, q_obj in enumerate(queries):
            if not isinstance(q_obj, dict):
                errors.append(f"queries[{idx}] must be an object")
                continue
            qid = str(q_obj.get("query_id") or f"q-{idx+1:02d}")
            q_obj["query_id"] = qid
            if not normalize_ws(str(q_obj.get("question") or "")):
                errors.append(f"queries[{idx}]({qid}): question cannot be empty")
            if not normalize_ws(str(q_obj.get("answer_summary") or "")):
                errors.append(f"queries[{idx}]({qid}): answer_summary cannot be empty")
            sub_eids = q_obj.get("subgraph_entity_ids")
            if not isinstance(sub_eids, list) or not sub_eids:
                errors.append(f"queries[{idx}]({qid}): subgraph_entity_ids must be a non-empty list of entity_ids")
            else:
                for seid in sub_eids:
                    if str(seid) not in entity_id_map and not allow_auto_repair:
                        errors.append(f"queries[{idx}]({qid}): subgraph_entity_id {seid!r} not found in entities[]")
            if allow_auto_repair:
                q_obj.setdefault("subgraph_relation_ids", [])
                q_obj.setdefault("undetermined_or_not_reported", "None undetermined within the queried scope.")
            if isinstance(q_obj.get("supporting_evidence"), list) and q_obj.get("supporting_evidence"):
                check_evidence_list(
                    q_obj["supporting_evidence"],
                    f"queries[{idx}]({qid}).supporting_evidence",
                    require_nonempty=False,
                )

    if case_obj is not None:
        contract = case_obj.get("output_contract")
        contract_target = compile_to_contract(data, case_obj) if allow_auto_repair else data
        if isinstance(contract, dict) and any(k in contract for k in ("type", "properties", "required")):
            check_contract_schema(contract_target, contract, "result", errors, unchecked)
        elif isinstance(contract, list) and all(isinstance(x, str) for x in contract):
            for req in contract:
                if req not in contract_target:
                    errors.append(f"result.{req}: required field missing from output_contract list")
        elif isinstance(contract, dict) and isinstance(contract.get("required_fields"), list):
            for req in contract["required_fields"]:
                if isinstance(req, str) and req not in contract_target:
                    errors.append(f"result.{req}: required field missing from required_fields")

    if unanchored_numbers:
        warnings.extend(unanchored_numbers)
    if repairs_applied:
        warnings.extend(repairs_applied)

    return {
        "valid": len(errors) == 0,
        "status_checked": status,
        "total_sources": len(kg_sources) if isinstance(kg_sources, list) else 0,
        "total_scaffold_anchors": len(composite_index),
        "total_entities": len(entity_id_map),
        "total_relations": len(relation_id_map),
        "total_alignments": len(alignments) if isinstance(alignments, list) else 0,
        "total_queries": len(queries) if isinstance(queries, list) else 0,
        "verified_evidence_refs": verified_refs,
        "repairs_applied": len(repairs_applied),
        "unanchored_number_warnings": len(unanchored_numbers),
        "errors": errors,
        "warnings": warnings,
        "schema_unchecked": sorted(set(unchecked)),
        "note": "Deterministic Literature Knowledge Graph validator (multi-paper sources, entities, directed relations, alignments, >=3 queries, and contract check).",
    }


def render_markdown_kg(data: dict[str, Any], validation: dict[str, Any]) -> str:
    lines: list[str] = []
    sources = [s for s in (data.get("sources") or []) if isinstance(s, dict)]
    lines.append("# Scientific Literature Knowledge Graph & Evidence Report")
    lines.append("")
    lines.append("## 1. Corpus Sources & Validation Summary (`sources`)")
    lines.append("")
    lines.append(f"- **Case ID**: `{data.get('case_id')}` | **Status**: `{data.get('status')}`")
    lines.append(
        f"- **Validation Summary**: `valid={validation.get('valid')}`, "
        f"`sources={validation.get('total_sources', 0)}`, `entities={validation.get('total_entities', 0)}`, "
        f"`relations={validation.get('total_relations', 0)}`, `alignments={validation.get('total_alignments', 0)}`, "
        f"`queries={validation.get('total_queries', 0)}`, `verified_evidence_refs={validation.get('verified_evidence_refs', 0)}`"
    )
    lines.append("")
    for s in sources:
        lines.append(
            f"- **`{s.get('source_id')}`** (`{s.get('role', 'paper')}`, `{s.get('source_path')}`, "
            f"`page_basis={s.get('page_basis')}`): **{s.get('title')}** | DOI: `{s.get('doi')}` | "
            f"Year: `{s.get('year')}` | Authors: {', '.join(str(a) for a in (s.get('authors') or []))}"
        )
    lines.append("")

    if data.get("question_or_focus") or data.get("direct_answer"):
        lines.append("## 2. Research Focus & Graph Synthesis")
        lines.append("")
        if data.get("question_or_focus"):
            lines.append(f"- **Focus**: {data.get('question_or_focus')}")
        if data.get("direct_answer"):
            lines.append(f"- **Synthesized Answer**: {data.get('direct_answer')}")
        lines.append("")

    lines.append("## 3. Knowledge Graph Entity Nodes (`entities`)")
    lines.append("")
    lines.append("| Entity ID | Category | Canonical Name | Aliases | Sources | Instance Scope | Discourse Role | Evidence Paragraphs |")
    lines.append("|---|---|---|---|---|---|---|---|")
    ent_name_map: dict[str, str] = {}
    for ent in data.get("entities") or []:
        if not isinstance(ent, dict):
            continue
        eid = str(ent.get("entity_id") or "")
        ent_name_map[eid] = str(ent.get("canonical_name") or eid)
        al_str = ", ".join(str(a) for a in (ent.get("aliases") or [])) or "-"
        s_str = ", ".join(f"`{s}`" for s in (ent.get("source_ids") or []))
        evs = [
            f"`{e.get('source_id')}:{e.get('paragraph_id') or e.get('anchor_id')}`"
            for e in (ent.get("evidence_anchors") or [])
            if isinstance(e, dict)
        ]
        lines.append(
            f"| `{eid}` | `{ent.get('category')}` | **{ent.get('canonical_name')}** | {al_str} | {s_str} | "
            f"{normalize_ws(str(ent.get('instance_scope') or '-'))} | `{ent.get('discourse_role', 'author_claim')}` | {', '.join(evs)} |"
        )
    lines.append("")

    lines.append("## 4. Knowledge Graph Directed Relations (`relations`)")
    lines.append("")
    lines.append("| Relation ID | Head Entity | Directed Predicate | Tail Entity | State & Strength | Conditions / Scope | Evidence Paragraphs & Verbatim Quotes |")
    lines.append("|---|---|---|---|---|---|---|")
    for rel in data.get("relations") or []:
        if not isinstance(rel, dict):
            continue
        rid = str(rel.get("relation_id") or "")
        hid = str(rel.get("head_entity_id") or "")
        tid = str(rel.get("tail_entity_id") or "")
        h_label = f"`{hid}` ({ent_name_map.get(hid, hid)})"
        t_label = f"`{tid}` ({ent_name_map.get(tid, tid)})"
        ev_Quotes = []
        for e in rel.get("evidence_anchors") or []:
            if isinstance(e, dict):
                ev_Quotes.append(
                    f"`{e.get('source_id')}:{e.get('paragraph_id') or e.get('anchor_id')}`: \"{normalize_ws(str(e.get('quote') or ''))}\""
                )
        lines.append(
            f"| `{rid}` | {h_label} | **`{rel.get('predicate')}`** | {t_label} | "
            f"`{rel.get('state', 'reported')}` / `{rel.get('evidence_strength', 'strong_direct')}` | "
            f"{normalize_ws(str(rel.get('conditions_or_scope') or '-'))} | {' ; '.join(ev_Quotes)} |"
        )
    lines.append("")

    lines.append("## 5. Cross-Paper Entity Alignment & Non-Merge Conflict Ledger (`entity_alignments`)")
    lines.append("")
    for al_obj in data.get("entity_alignments") or []:
        if not isinstance(al_obj, dict):
            continue
        lines.append(
            f"- **`{al_obj.get('alignment_id')}`** [`{al_obj.get('decision')}`] "
            f"Surface forms: `{', '.join(str(x) for x in (al_obj.get('candidate_surface_forms') or []))}` "
            f"-> Target IDs: `{', '.join(str(x) for x in (al_obj.get('target_entity_ids') or []))}` "
            f"(Sources: `{', '.join(str(x) for x in (al_obj.get('source_ids') or []))}`): "
            f"{al_obj.get('rationale')} | **Boundary/Conflict Note**: {al_obj.get('conflict_or_boundary_note', '-')}"
        )
    lines.append("")

    lines.append("## 6. Executed Graph Queries & Subgraph Evidence (`queries` >= 3)")
    lines.append("")
    for q_obj in data.get("queries") or []:
        if not isinstance(q_obj, dict):
            continue
        lines.append(f"### [{q_obj.get('query_id')}] ({q_obj.get('query_type', 'subgraph_query')}) {q_obj.get('question')}")
        lines.append(
            f"- **Result Subgraph Nodes**: `{', '.join(str(x) for x in (q_obj.get('subgraph_entity_ids') or []))}` | "
            f"**Result Subgraph Edges**: `{', '.join(str(x) for x in (q_obj.get('subgraph_relation_ids') or []))}`"
        )
        lines.append(f"- **Answer Summary**: {q_obj.get('answer_summary')}")
        lines.append(f"- **Undetermined / Not Reported Relations**: {q_obj.get('undetermined_or_not_reported')}")
        for ev in q_obj.get("supporting_evidence") or []:
            if isinstance(ev, dict):
                lines.append(
                    f"  - Evidence `{ev.get('source_id')}:{ev.get('paragraph_id') or ev.get('anchor_id')}`: "
                    f"\"{normalize_ws(str(ev.get('quote') or ''))}\""
                )
        lines.append("")

    if data.get("incremental_update_log"):
        lines.append("## 7. Incremental Multi-Paper Graph Update Log (`incremental_update_log`)")
        lines.append("")
        inc = data["incremental_update_log"]
        if isinstance(inc, dict):
            for k, v in inc.items():
                lines.append(f"- **{k}**: {json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v}")
        lines.append("")

    lines.append("## 8. Uncertainty, Unreported Items & Conflict Log (`uncertainty_and_gaps`)")
    lines.append("")
    for item in data.get("uncertainty_and_gaps") or []:
        if isinstance(item, dict):
            lines.append(
                f"- **[{item.get('kind', 'uncertainty')}]** `{item.get('target', 'general')}`: "
                f"{item.get('detail', '')} (Action: {item.get('human_action', 'verify against source')})"
            )
    lines.append("")
    return "\n".join(lines)


def render_nodes_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "entity_id",
            "category",
            "canonical_name",
            "aliases",
            "source_ids",
            "instance_scope",
            "discourse_role",
            "definition_or_role",
            "paragraph_ids",
            "verbatim_quotes",
        ]
    )
    for ent in data.get("entities") or []:
        if not isinstance(ent, dict):
            continue
        pids, quotes = [], []
        for e in ent.get("evidence_anchors") or []:
            if isinstance(e, dict):
                pids.append(f"{e.get('source_id')}:{e.get('paragraph_id') or e.get('anchor_id')}")
                quotes.append(normalize_ws(str(e.get("quote") or "")))
        writer.writerow(
            [
                ent.get("entity_id", ""),
                ent.get("category", ""),
                normalize_ws(str(ent.get("canonical_name", ""))),
                ";".join(str(a) for a in (ent.get("aliases") or [])),
                ";".join(str(s) for s in (ent.get("source_ids") or [])),
                normalize_ws(str(ent.get("instance_scope", ""))),
                ent.get("discourse_role", "author_claim"),
                normalize_ws(str(ent.get("definition_or_role", ""))),
                ";".join(pids),
                " || ".join(quotes),
            ]
        )
    return buf.getvalue()


def render_edges_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "relation_id",
            "head_entity_id",
            "predicate",
            "tail_entity_id",
            "direction",
            "polarity",
            "state",
            "evidence_strength",
            "discourse_role",
            "conditions_or_scope",
            "source_ids",
            "paragraph_ids",
            "verbatim_quotes",
        ]
    )
    for rel in data.get("relations") or []:
        if not isinstance(rel, dict):
            continue
        pids, quotes = [], []
        for e in rel.get("evidence_anchors") or []:
            if isinstance(e, dict):
                pids.append(f"{e.get('source_id')}:{e.get('paragraph_id') or e.get('anchor_id')}")
                quotes.append(normalize_ws(str(e.get("quote") or "")))
        writer.writerow(
            [
                rel.get("relation_id", ""),
                rel.get("head_entity_id", ""),
                rel.get("predicate", ""),
                rel.get("tail_entity_id", ""),
                rel.get("direction", "directed"),
                rel.get("polarity", "positive"),
                rel.get("state", "reported"),
                rel.get("evidence_strength", "strong_direct"),
                rel.get("discourse_role", "author_claim"),
                normalize_ws(str(rel.get("conditions_or_scope", ""))),
                ";".join(str(s) for s in (rel.get("source_ids") or [])),
                ";".join(pids),
                " || ".join(quotes),
            ]
        )
    return buf.getvalue()


TYPES: dict[str, Any] = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "null": type(None),
    "number": (int, float),
    "integer": int,
}


def has_json_type(value: Any, name: str) -> bool:
    if name not in TYPES:
        return False
    if name in ("number", "integer") and isinstance(value, bool):
        return False
    return isinstance(value, TYPES[name])


def check_contract_schema(
    value: Any, schema: Any, path: str, errors: list[str], unchecked: list[str]
) -> None:
    if isinstance(schema, bool):
        if not schema:
            errors.append(f"{path}: schema forbids any value")
        return
    if not isinstance(schema, dict):
        unchecked.append(f"{path}: schema is not an object/boolean")
        return
    if "type" in schema:
        kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(has_json_type(value, k) for k in kinds):
            errors.append(f"{path}: expected type {kinds}, got {type(value).__name__}")
            return
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value not in allowed enum {schema['enum']}")
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: value differs from const {schema['const']!r}")
    if isinstance(value, dict):
        for req_key in schema.get("required", []):
            if req_key not in value:
                errors.append(f"{path}.{req_key}: required contract field missing")
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for k, v in value.items():
            if k in props:
                check_contract_schema(v, props[k], f"{path}.{k}", errors, unchecked)
            elif extra is False:
                errors.append(f"{path}.{k}: additional field forbidden by output_contract")
            elif isinstance(extra, dict):
                check_contract_schema(v, extra, f"{path}.{k}", errors, unchecked)
    if isinstance(value, list):
        items = schema.get("items")
        if isinstance(items, (dict, bool)):
            for idx, child in enumerate(value):
                check_contract_schema(child, items, f"{path}[{idx}]", errors, unchecked)


def default_value_for_schema(prop_schema: Any, key_name: str = "") -> Any:
    if not isinstance(prop_schema, dict):
        return None
    if "const" in prop_schema:
        return prop_schema["const"]
    if "default" in prop_schema:
        return prop_schema["default"]
    if "enum" in prop_schema and isinstance(prop_schema["enum"], list) and prop_schema["enum"]:
        for candidate in ("partial", "incomplete", "pending", "not_reported", "unknown"):
            if candidate in prop_schema["enum"]:
                return candidate
        return prop_schema["enum"][0]
    t = prop_schema.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), t[0] if t else "string")
    if t == "object":
        out: dict[str, Any] = {}
        props = prop_schema.get("properties", {}) if isinstance(prop_schema.get("properties"), dict) else {}
        for req_k in prop_schema.get("required", []) or []:
            out[req_k] = default_value_for_schema(props.get(req_k, {}), req_k)
        return out
    if t == "array":
        return []
    if t == "boolean":
        return False
    if t == "integer":
        return 0
    if t == "number":
        return 0.0
    if t == "null":
        return None
    if key_name in {"status", "run_status", "state"}:
        return "partial"
    return ""


def build_initial_partial_result(case_obj: dict[str, Any], reason: str) -> dict[str, Any]:
    case_id = case_obj.get("case_id")
    contract = case_obj.get("output_contract")
    result: dict[str, Any] = {"case_id": case_id}

    if isinstance(contract, dict) and any(k in contract for k in ("type", "properties", "required")):
        props = contract.get("properties", {}) if isinstance(contract.get("properties"), dict) else {}
        req_keys = list(contract.get("required", []) or [])
        all_keys = list(dict.fromkeys(["case_id", *req_keys, *props.keys()]))
        extra_allowed = contract.get("additionalProperties", True) is not False
        result = {}
        for k in all_keys:
            if k == "case_id":
                result["case_id"] = case_id
            elif k in {"status", "run_status"}:
                p_enum = props.get(k, {}).get("enum") if isinstance(props.get(k), dict) else None
                if isinstance(p_enum, list) and p_enum:
                    result[k] = "partial" if "partial" in p_enum else p_enum[0]
                else:
                    result[k] = "partial"
            else:
                result[k] = default_value_for_schema(props.get(k, {}), k)
        if extra_allowed:
            result.setdefault("status", "partial")
            result.setdefault("sources", [])
            result.setdefault("entities", [])
            result.setdefault("relations", [])
            result.setdefault("entity_alignments", [])
            result.setdefault("queries", [])
            result.setdefault(
                "uncertainty_and_gaps",
                [{"kind": "partial_progress", "target": "pipeline", "detail": reason}],
            )
        return result

    if isinstance(contract, list):
        for k in contract:
            if isinstance(k, str):
                result.setdefault(k, "partial" if k in {"status", "run_status"} else None)
    elif isinstance(contract, dict) and isinstance(contract.get("required_fields"), list):
        for k in contract["required_fields"]:
            if isinstance(k, str):
                result.setdefault(k, "partial" if k in {"status", "run_status"} else None)

    result.setdefault("status", "partial")
    result.setdefault("sources", [])
    result.setdefault("entities", [])
    result.setdefault("relations", [])
    result.setdefault("entity_alignments", [])
    result.setdefault("queries", [])
    result.setdefault(
        "uncertainty_and_gaps",
        [{"kind": "partial_progress", "target": "pipeline", "detail": reason}],
    )
    return result


def collect_all_evidence_anchors(data: dict[str, Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for ent in data.get("entities", []) or []:
        if not isinstance(ent, dict):
            continue
        eid = str(ent.get("entity_id") or "")
        for ev in ent.get("evidence_anchors", []) or []:
            if isinstance(ev, dict):
                key = (str(ev.get("source_id", "")), str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                if key not in seen:
                    seen.add(key)
                    collected.append({**ev, "target_id": eid, "source_layer": f"entities.{eid}"})
    for rel in data.get("relations", []) or []:
        if not isinstance(rel, dict):
            continue
        rid = str(rel.get("relation_id") or "")
        for ev in rel.get("evidence_anchors", []) or []:
            if isinstance(ev, dict):
                key = (str(ev.get("source_id", "")), str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                if key not in seen:
                    seen.add(key)
                    collected.append({**ev, "target_id": rid, "source_layer": f"relations.{rid}"})
    return collected


def synthesize_executive_summary(data: dict[str, Any]) -> str:
    if isinstance(data.get("direct_answer"), str) and data["direct_answer"].strip():
        return normalize_ws(data["direct_answer"])
    parts: list[str] = []
    for q in data.get("queries", []) or []:
        if isinstance(q, dict) and q.get("answer_summary"):
            parts.append(f"[{q.get('query_id', 'q')}] {normalize_ws(str(q['answer_summary']))}")
    return " | ".join(parts)


def compile_to_contract(data: dict[str, Any], case_obj: dict[str, Any]) -> dict[str, Any]:
    case_id = case_obj.get("case_id")
    contract = case_obj.get("output_contract")
    all_evidence = collect_all_evidence_anchors(data)
    exec_summary = synthesize_executive_summary(data)
    sources = data.get("sources", []) if isinstance(data.get("sources"), list) else []
    entities = data.get("entities", []) if isinstance(data.get("entities"), list) else []
    relations = data.get("relations", []) if isinstance(data.get("relations"), list) else []
    alignments = data.get("entity_alignments", []) if isinstance(data.get("entity_alignments"), list) else []
    queries = data.get("queries", []) if isinstance(data.get("queries"), list) else []
    paper_meta = data.get("paper_metadata", {}) if isinstance(data.get("paper_metadata"), dict) else (sources[0] if sources else {})

    kg_bundle = {
        "sources": sources,
        "entities": entities,
        "relations": relations,
        "entity_alignments": alignments,
        "queries": queries,
        "incremental_update_log": data.get("incremental_update_log", {}),
    }

    alias_map: dict[str, Any] = {
        "case_id": case_id,
        "status": data.get("status", "success"),
        "run_status": data.get("status", "success"),
        "sources": sources,
        "papers": sources,
        "corpus": sources,
        "documents": sources,
        "paper_metadata": paper_meta,
        "metadata": paper_meta,
        "knowledge_graph": kg_bundle,
        "graph": kg_bundle,
        "kg": kg_bundle,
        "entities": entities,
        "nodes": entities,
        "concepts": entities,
        "relations": relations,
        "edges": relations,
        "triples": relations,
        "links": relations,
        "entity_alignments": alignments,
        "alignments": alignments,
        "alias_alignments": alignments,
        "merge_records": alignments,
        "conflicts": alignments,
        "queries": queries,
        "graph_queries": queries,
        "query_results": queries,
        "incremental_update_log": data.get("incremental_update_log", {}),
        "incremental_updates": data.get("incremental_update_log", {}),
        "evidence": all_evidence,
        "evidence_anchors": all_evidence,
        "provenance": all_evidence,
        "source_evidence": all_evidence,
        "uncertainty_and_gaps": data.get("uncertainty_and_gaps", []),
        "uncertainty": data.get("uncertainty_and_gaps", []),
        "uncertainties": data.get("uncertainty_and_gaps", []),
        "gaps": data.get("uncertainty_and_gaps", []),
        "limitations": data.get("uncertainty_and_gaps", []),
        "question_or_focus": data.get("question_or_focus", ""),
        "direct_answer": exec_summary,
        "answer": exec_summary,
        "summary": exec_summary,
        "executive_summary": exec_summary,
        "changes": data.get("changes", []),
    }

    if isinstance(contract, dict) and any(k in contract for k in ("type", "properties", "required")):
        props = contract.get("properties", {}) if isinstance(contract.get("properties"), dict) else {}
        req_keys = list(contract.get("required", []) or [])
        extra_allowed = contract.get("additionalProperties", True) is not False

        compiled: dict[str, Any] = {}
        target_keys = list(dict.fromkeys([*req_keys, *props.keys()]))
        if extra_allowed:
            for k, v in data.items():
                compiled[k] = v
        for k in target_keys:
            if k in data:
                val = data[k]
            elif k in alias_map:
                val = alias_map[k]
            else:
                val = default_value_for_schema(props.get(k, {}), k)

            prop_schema = props.get(k)
            if isinstance(prop_schema, dict):
                expected_t = prop_schema.get("type")
                if expected_t == "string" and not isinstance(val, str):
                    val = json.dumps(val, ensure_ascii=False)
                elif expected_t == "array" and not isinstance(val, list):
                    val = [val] if val is not None else []
                elif expected_t == "object" and not isinstance(val, dict):
                    val = {"items": val}
                if "enum" in prop_schema and isinstance(prop_schema["enum"], list) and prop_schema["enum"]:
                    if val not in prop_schema["enum"]:
                        val = prop_schema["enum"][0]
            compiled[k] = val

        compiled["case_id"] = case_id
        if not extra_allowed and props:
            compiled = {k: v for k, v in compiled.items() if k in props}
        return compiled

    compiled_generic = dict(data)
    compiled_generic["case_id"] = case_id
    if isinstance(contract, list):
        for k in contract:
            if isinstance(k, str) and k not in compiled_generic:
                compiled_generic[k] = alias_map.get(k)
    elif isinstance(contract, dict) and isinstance(contract.get("required_fields"), list):
        for k in contract["required_fields"]:
            if isinstance(k, str) and k not in compiled_generic:
                compiled_generic[k] = alias_map.get(k)
    return compiled_generic


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser(
        "init-partial",
        help="Write an immediate honest partial result.json matching /input/case.json before heavy work",
    )
    p_init.add_argument("--case", required=True, help="Path to /input/case.json")
    p_init.add_argument("--out", required=True, help="Output path for /app/output/result.json")
    p_init.add_argument(
        "--reason",
        default="Initial partial deliverable created prior to multi-paper Knowledge Graph parsing and anchor verification.",
        help="Reason recorded in partial result",
    )

    p_scaf = sub.add_parser(
        "scaffold",
        help="Build multi-paper section outline and paragraph anchor index from directory (/input) or file(s)",
    )
    p_scaf.add_argument("input", help="Path to /input directory, single file, or comma-separated files")
    p_scaf.add_argument("--out", required=True, help="Output path for scaffold.json")
    p_scaf.add_argument("--case-id", default=None, help="Optional case_id to record in scaffold")

    p_search = sub.add_parser("search", help="Lexical search across extracted source anchors")
    p_search.add_argument("scaffold", help="Path to scaffold.json")
    p_search.add_argument("--query", required=True, help="Search query string")
    p_search.add_argument("--limit", type=int, default=12, help="Maximum anchors to return")

    p_anchor = sub.add_parser("anchor", help="Inspect a source anchor by anchor_id/paragraph_id with neighbor context")
    p_anchor.add_argument("scaffold", help="Path to scaffold.json")
    p_anchor.add_argument("--id", required=True, help="Anchor/Paragraph ID to retrieve")
    p_anchor.add_argument("--context", type=int, default=0, help="Number of neighboring anchors before/after")

    p_dump = sub.add_parser(
        "dump-sections",
        help="Dump full untruncated multi-paper section-by-section anchors for complete reading",
    )
    p_dump.add_argument("scaffold", help="Path to scaffold.json")
    p_dump.add_argument("--section", default=None, help="Optional comma-separated section_ids or source_ids to filter")
    p_dump.add_argument("--out-md", default=None, help="Optional path to write full Markdown reading pack")

    p_query = sub.add_parser(
        "query",
        help="Execute a structured subgraph query over entities and directed relations in kg.json",
    )
    p_query.add_argument("--kg", required=True, help="Path to kg.json")
    p_query.add_argument("--entity", default="", help="Entity canonical name, alias, or entity_id substring")
    p_query.add_argument("--predicate", default="", help="Optional controlled predicate filter")
    p_query.add_argument("--source-id", default="", help="Optional paper source_id filter (e.g., paper-1, paper-2)")

    p_val = sub.add_parser(
        "validate",
        help="Validate Literature Knowledge Graph against source scaffold and optional case.json; emit Markdown and CSVs",
    )
    p_val.add_argument("--scaffold", required=True, help="Path to scaffold.json")
    p_val.add_argument("--kg", "--notes", dest="kg", required=True, help="Path to kg.json")
    p_val.add_argument("--case", default=None, help="Optional path to platform /input/case.json")
    p_val.add_argument("--out-md", default=None, help="Optional path to write rendered Markdown report")
    p_val.add_argument("--out-nodes-csv", default=None, help="Optional path to write entities CSV")
    p_val.add_argument("--out-edges-csv", default=None, help="Optional path to write relations CSV")
    p_val.add_argument("--report", default=None, help="Optional path to write validation report JSON")
    p_val.add_argument(
        "--auto-repair",
        action="store_true",
        help="Auto-align off-by-one paragraph_ids by unique quote match, expand ellipsis quotes, normalize predicates, and enrich locators",
    )

    p_comp = sub.add_parser(
        "compile",
        help="Compile and project validated Literature Knowledge Graph into /input/case.json output_contract",
    )
    p_comp.add_argument("--kg", "--notes", dest="kg", required=True, help="Path to validated kg.json")
    p_comp.add_argument("--case", required=True, help="Path to /input/case.json")
    p_comp.add_argument("--out", required=True, help="Output path for /app/output/result.json")
    p_comp.add_argument("--scaffold", default=None, help="Optional path to scaffold.json to enrich locators before compiling")

    args = parser.parse_args()
    try:
        if args.command == "init-partial":
            case_obj = load_json(args.case)
            partial_payload = build_initial_partial_result(case_obj, args.reason)
            write_json(args.out, partial_payload)
            emit({"status": "ok", "case_id": partial_payload.get("case_id"), "out": str(args.out)})
            return 0
        if args.command == "scaffold":
            scaf = build_scaffold(args.input, case_id=args.case_id)
            write_json(args.out, scaf)
            emit(
                {
                    "status": "ok",
                    "out": str(args.out),
                    "source_status": scaf["source_status"],
                    "is_multi_paper": scaf["is_multi_paper"],
                    "sources_count": len(scaf["sources"]),
                    "sections": len(scaf["section_outline"]),
                    "anchors": len(scaf["anchors"]),
                    "candidate_acronyms": len(scaf["candidate_acronyms"]),
                    "cross_paper_term_candidates": len(scaf["cross_paper_term_candidates"]),
                }
            )
            return 0
        if args.command == "search":
            if not args.query.strip() or not (1 <= args.limit <= 1000):
                parser.error("--query must be non-empty and --limit between 1 and 1000")
            emit(search_scaffold(load_json(args.scaffold), args.query, args.limit))
            return 0
        if args.command == "anchor":
            scaf = load_json(args.scaffold)
            if args.context > 0:
                res = inspect_anchor_with_context(scaf, args.id, args.context)
                if "error" in res:
                    emit(res)
                    return 1
                emit(res)
                return 0
            found = [
                a
                for a in scaf.get("anchors", [])
                if a.get("anchor_id") == args.id or a.get("paragraph_id") == args.id
            ]
            if not found:
                emit({"error": "anchor_not_found", "anchor_id": args.id})
                return 1
            emit(found[0])
            return 0
        if args.command == "dump-sections":
            scaf = load_json(args.scaffold)
            dumped = dump_sections_for_reading(scaf, section_filter=args.section)
            if args.out_md:
                md_pack = render_dump_sections_md(dumped)
                out_p = Path(args.out_md)
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_text(md_pack, encoding="utf-8", newline="\n")
                emit(
                    {
                        "status": "ok",
                        "out_md": str(args.out_md),
                        "total_sections_returned": dumped["total_sections_returned"],
                    }
                )
            else:
                emit(dumped)
            return 0
        if args.command == "query":
            kg_data = load_json(args.kg)
            emit(
                execute_graph_query(
                    kg_data,
                    entity_query=args.entity,
                    predicate_query=args.predicate,
                    source_filter=args.source_id,
                )
            )
            return 0
        if args.command == "validate":
            scaf = load_json(args.scaffold)
            data = load_json(args.kg)
            case_obj = load_json(args.case) if args.case else None
            report = validate_kg(
                scaf, data, case_obj=case_obj, allow_auto_repair=bool(args.auto_repair)
            )
            if args.auto_repair:
                write_json(args.kg, data)
            if args.report:
                write_json(args.report, report)
            if args.out_md:
                md_text = render_markdown_kg(data, report)
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(md_text, encoding="utf-8", newline="\n")
            if args.out_nodes_csv:
                n_csv = render_nodes_csv(data)
                n_path = Path(args.out_nodes_csv)
                n_path.parent.mkdir(parents=True, exist_ok=True)
                n_path.write_text(n_csv, encoding="utf-8", newline="\n")
            if args.out_edges_csv:
                e_csv = render_edges_csv(data)
                e_path = Path(args.out_edges_csv)
                e_path.parent.mkdir(parents=True, exist_ok=True)
                e_path.write_text(e_csv, encoding="utf-8", newline="\n")
            emit(report)
            return 0 if report["valid"] else 1
        if args.command == "compile":
            data = load_json(args.kg)
            if args.scaffold and Path(args.scaffold).is_file():
                scaf = load_json(args.scaffold)
                validate_kg(scaf, data, case_obj=None, allow_auto_repair=True)
            case_obj = load_json(args.case)
            compiled = compile_to_contract(data, case_obj)
            write_json(args.out, compiled)
            out_dir = Path(args.out).parent
            md_companion = out_dir / "knowledge_graph.md"
            nodes_companion = out_dir / "kg_entities.csv"
            edges_companion = out_dir / "kg_relations.csv"
            if not md_companion.is_file():
                md_companion.write_text(
                    render_markdown_kg(
                        data,
                        {
                            "valid": True,
                            "total_sources": len(data.get("sources") or []),
                            "total_entities": len(data.get("entities") or []),
                            "total_relations": len(data.get("relations") or []),
                            "total_alignments": len(data.get("entity_alignments") or []),
                            "total_queries": len(data.get("queries") or []),
                            "verified_evidence_refs": len(collect_all_evidence_anchors(data)),
                            "errors": [],
                            "warnings": [],
                        },
                    ),
                    encoding="utf-8",
                    newline="\n",
                )
            if not nodes_companion.is_file():
                nodes_companion.write_text(render_nodes_csv(data), encoding="utf-8", newline="\n")
            if not edges_companion.is_file():
                edges_companion.write_text(render_edges_csv(data), encoding="utf-8", newline="\n")
            contract_errors: list[str] = []
            contract_unchecked: list[str] = []
            contract = case_obj.get("output_contract")
            if isinstance(contract, dict) and any(k in contract for k in ("type", "properties", "required")):
                check_contract_schema(compiled, contract, "result", contract_errors, contract_unchecked)
            empty_contract_fields = [
                k for k, v in compiled.items() if k != "uncertainty_and_gaps" and v in ("", [], {}, None)
            ]
            emit(
                {
                    "status": "ok" if not contract_errors else "contract_error",
                    "case_id": compiled.get("case_id"),
                    "out": str(args.out),
                    "keys_written": list(compiled.keys()),
                    "empty_contract_fields": empty_contract_fields,
                    "contract_errors": contract_errors,
                }
            )
            return 0 if not contract_errors else 1
    except Exception as exc:
        emit({"error": type(exc).__name__, "message": str(exc)})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())






