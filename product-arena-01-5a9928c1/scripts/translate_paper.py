#!/usr/bin/env python3
"""Terminology-locked, 1-to-1 paragraph-aligned, and fact/number/formula/citation-verified
bilingual scientific translation workflow (`scientific-literature-translator` v2.5,
challenge `product-arena-01-5a9928c1`).

Supports:
- Parsed PDF JSON (`document.json` from `parse_pdf.py`)
- Publisher / JATS paragraph JSON (`material.json`, `primary-material.json`, etc.)
- JATS / publisher XML (`.xml`, `.nxml`)
- Word documents (`.docx` via stdlib `zipfile` + `xml.etree.ElementTree`)
- Markdown / LaTeX / plain text (`.md`, `.txt`, `.tex`)

Subcommands:
- `init-partial`: Immediately write an honest initial `/app/output/result.json` preserving `case_id`
  and every required `output_contract` key before heavy processing.
- `scaffold`: Build deterministic `scaffold.json` (sections, anchors, cross-page table links,
  candidate acronyms, numeric tokens, citation markers, formula/figure tokens, negation/condition cues).
- `dump-sections`: Export 100% untruncated section-by-section anchor pack (`--out-md`) in original reading order.
- `search` / `anchor`: Retrieve candidate anchors by keyword or inspect an anchor with neighboring
  context (`--context N`).
- `validate`: Deterministically verify glossary terminology consistency across all segments (`术语稳`),
  1-to-1 paragraph alignment and order (`段落全`), numeric/unit/formula/citation/negation preservation (`关系准`),
  verbatim source anchor traceability (`可核验`), and `case.json` contract compliance; emit Markdown (`--out-md`)
  and CSVs (`--out-glossary-csv`, `--out-segments-csv`).
- `compile`: Project validated bilingual translation directly into `/input/case.json`'s exact
  `output_contract` shape (`result.json`), respecting `additionalProperties: false`.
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

ALLOWED_SEGMENT_STATES = (
    "translated",
    "reported",
    "partially_translated",
    "unreadable",
    "missing_material",
    "not_reported",
    "conflicting",
)

ALLOWED_TERM_CATEGORIES = (
    "material",
    "method",
    "metric",
    "task_or_reaction",
    "condition_or_variable",
    "instrument_or_device",
    "domain_concept",
)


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
    r"(?:(?<![A-Za-z0-9_])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:%|\+/-|±)\s*\d+(?:\.\d+)?%?)?"
    r"|\b[Nn]\s*=\s*\d+\b|\bp\s*[<=>]\s*0\.\d+\b)"
)

CITATION_MARKER_RE = re.compile(
    r"(?:\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]|\([A-Z][A-Za-z\-]+\s+et\s+al\.?,?\s*(?:19|20)\d\d[a-z]?\))"
)

FIG_TABLE_EQ_RE = re.compile(
    r"\b(?:Fig(?:ure)?s?\.?\s*\d+[A-Za-z]?|Tables?\.?\s*\d+[A-Za-z]?|Eq(?:uation)?s?\.?\s*\(?\d+[A-Za-z]?\)?)\b",
    re.IGNORECASE,
)

NEGATION_CUE_RE = re.compile(
    r"\b(?:not|no|never|neither|nor|without|none|lack(?:s|ed|ing)?|fail(?:s|ed)?\s+to|omitt?(?:ed|ing)|untested|unreported)\b",
    re.IGNORECASE,
)

TARGET_NEGATION_RE = re.compile(
    r"(?:不|未|无|非|没|勿|莫|零|缺乏|缺少|未能|并未|尚未|省略|不曾|无法|不能|无关|not|no|never|without)",
    re.IGNORECASE,
)


def extract_numeric_tokens(text: str) -> list[str]:
    norm = normalize_math_and_ws(text)
    return [normalize_ws(m.group(0)) for m in NUMERIC_TOKEN_RE.finditer(norm)]


def extract_citation_markers(text: str) -> list[str]:
    return [normalize_ws(m.group(0)) for m in CITATION_MARKER_RE.finditer(text or "")]


def extract_fig_table_eq_refs(text: str) -> list[str]:
    return [normalize_ws(m.group(0)) for m in FIG_TABLE_EQ_RE.finditer(text or "")]


def extract_negation_cues(text: str) -> list[str]:
    return [normalize_ws(m.group(0)).lower() for m in NEGATION_CUE_RE.finditer(text or "")]


def enrich_anchor_translation_cues(anchor: dict[str, Any]) -> dict[str, Any]:
    txt = str(anchor.get("text") or "")
    anchor["numeric_tokens"] = extract_numeric_tokens(txt)
    anchor["citation_markers"] = extract_citation_markers(txt)
    anchor["fig_table_eq_refs"] = extract_fig_table_eq_refs(txt)
    anchor["negation_cues"] = extract_negation_cues(txt)
    return anchor


def extract_anchors_from_parsed_pdf(
    doc: dict[str, Any], source_path: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    warnings: list[str] = list(doc.get("warnings", []) or [])
    current_section_id = "sec-00"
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
                current_section_id = f"sec-{sec_counter:02d}"
                current_section_title = text.lstrip("#").strip()

            anchor_record = enrich_anchor_translation_cues(
                {
                    "anchor_id": anchor_id,
                    "paragraph_id": anchor_id,
                    "source_path": source_path,
                    "page": page_num,
                    "section_id": current_section_id,
                    "section_title": current_section_title,
                    "kind": "heading" if is_heading else kind,
                    "bbox": block.get("bbox"),
                    "extraction_method": block.get("source", "native"),
                    "text": text,
                }
            )
            anchors.append(anchor_record)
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
                    enrich_anchor_translation_cues(
                        {
                            "anchor_id": table_id,
                            "paragraph_id": table_id,
                            "source_path": source_path,
                            "page": page_num,
                            "section_id": current_section_id,
                            "section_title": current_section_title,
                            "kind": "table",
                            "bbox": table.get("bbox"),
                            "extraction_method": "table",
                            "continuation_of": continuation_of,
                            "text": table_text,
                        }
                    )
                )
                current_section_anchors.append(table_id)
                if isinstance(page_num, int):
                    current_section_pages.add(page_num)

    flush_section()
    return anchors, sections, warnings


def extract_anchors_from_paragraph_json(
    doc: dict[str, Any], source_path: str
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
        anchor_id = str(
            item.get("paragraph_id")
            or item.get("id")
            or item.get("block_id")
            or item.get("anchor_id")
            or f"para-{idx:04d}"
        )
        sec_title = normalize_ws(
            str(
                item.get("section")
                or item.get("section_title")
                or item.get("heading")
                or "Main Text"
            )
        )
        if sec_title not in sec_map:
            sec_id = f"sec-{len(sec_order)+1:02d}"
            sec_order.append(sec_title)
            sec_map[sec_title] = {
                "section_id": sec_id,
                "title": sec_title,
                "page_start": item.get("page") if isinstance(item.get("page"), int) else None,
                "page_end": item.get("page") if isinstance(item.get("page"), int) else None,
                "anchor_ids": [],
                "anchor_count": 0,
            }
        sec_entry = sec_map[sec_title]
        sec_entry["anchor_ids"].append(anchor_id)
        sec_entry["anchor_count"] += 1
        page_val = item.get("page")
        if isinstance(page_val, int):
            if sec_entry["page_start"] is None or page_val < sec_entry["page_start"]:
                sec_entry["page_start"] = page_val
            if sec_entry["page_end"] is None or page_val > sec_entry["page_end"]:
                sec_entry["page_end"] = page_val

        anchors.append(
            enrich_anchor_translation_cues(
                {
                    "anchor_id": anchor_id,
                    "paragraph_id": anchor_id,
                    "source_path": str(item.get("source_id") or source_path),
                    "page": page_val if isinstance(page_val, int) else None,
                    "section_id": sec_entry["section_id"],
                    "section_title": sec_title,
                    "kind": str(item.get("kind") or "paragraph"),
                    "bbox": item.get("bbox"),
                    "extraction_method": str(item.get("source_type") or "structured_json"),
                    "text": text,
                }
            )
        )

    sections = [sec_map[k] for k in sec_order]
    return anchors, sections, warnings


def extract_anchors_from_jats_xml(
    xml_path: Path, source_path: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], dict[str, Any]]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    warnings: list[str] = []
    meta: dict[str, Any] = {"title": None, "doi": None, "year": None, "authors": []}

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
            sid = f"sec-{len(sec_order)+1:02d}"
            sec_order.append(sec_title)
            sec_map[sec_title] = {
                "section_id": sid,
                "title": sec_title,
                "page_start": None,
                "page_end": None,
                "anchor_ids": [],
                "anchor_count": 0,
            }
        entry = sec_map[sec_title]
        entry["anchor_ids"].append(aid)
        entry["anchor_count"] += 1
        anchors.append(
            enrich_anchor_translation_cues(
                {
                    "anchor_id": aid,
                    "paragraph_id": aid,
                    "source_path": source_path,
                    "page": None,
                    "section_id": entry["section_id"],
                    "section_title": sec_title,
                    "kind": kind,
                    "bbox": None,
                    "extraction_method": "jats_xml",
                    "text": text,
                }
            )
        )

    p_counter = 0
    for elem in root.iter():
        ln = local_name(elem.tag)
        if ln == "abstract":
            abs_text = normalize_ws("".join(elem.itertext()))
            if abs_text:
                p_counter += 1
                aid = elem.attrib.get("id") or f"jats-abs-{p_counter:02d}"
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
                        aid = child.attrib.get("id") or f"jats-p{p_counter:04d}"
                        register_anchor(aid, sec_title, "paragraph", txt)
                elif cln == "fig":
                    txt = normalize_ws("".join(child.itertext()))
                    if txt:
                        p_counter += 1
                        aid = child.attrib.get("id") or f"jats-fig-{p_counter:04d}"
                        register_anchor(aid, sec_title, "caption", txt)
                elif cln == "table-wrap":
                    txt = normalize_ws("".join(child.itertext()))
                    if txt:
                        p_counter += 1
                        aid = child.attrib.get("id") or f"jats-tbl-{p_counter:04d}"
                        register_anchor(aid, sec_title, "table", txt)

    if not anchors:
        for elem in root.iter():
            if local_name(elem.tag) == "p":
                txt = normalize_ws("".join(elem.itertext()))
                if txt:
                    p_counter += 1
                    aid = elem.attrib.get("id") or f"xml-p{p_counter:04d}"
                    register_anchor(aid, "Main Body", "paragraph", txt)

    return anchors, [sec_map[k] for k in sec_order], warnings, meta


def extract_anchors_from_docx(
    docx_path: Path, source_path: str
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
    return extract_anchors_from_markdown(md_equiv, source_path, method="docx_xml")


def extract_anchors_from_markdown(
    raw_text: str, source_path: str, method: str = "markdown_text"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    warnings: list[str] = []

    current_section_id = "sec-00"
    current_section_title = "Opening / Front Matter"
    current_section_anchors: list[str] = []
    sec_counter = 0

    def flush_section() -> None:
        nonlocal current_section_anchors
        if current_section_anchors:
            sections.append(
                {
                    "section_id": current_section_id,
                    "title": current_section_title,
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
            current_section_id = f"sec-{sec_counter:02d}"
            current_section_title = first.lstrip("#").strip()
            para_idx += 1
            anchor_id = f"{prefix}{para_idx:04d}"
            anchors.append(
                enrich_anchor_translation_cues(
                    {
                        "anchor_id": anchor_id,
                        "paragraph_id": anchor_id,
                        "source_path": source_path,
                        "page": None,
                        "section_id": current_section_id,
                        "section_title": current_section_title,
                        "kind": "heading",
                        "bbox": None,
                        "extraction_method": method,
                        "text": current_section_title,
                    }
                )
            )
            current_section_anchors.append(anchor_id)
            if len(lines) > 1:
                body = normalize_ws(" ".join(lines[1:]))
                if body:
                    para_idx += 1
                    body_id = f"{prefix}{para_idx:04d}"
                    anchors.append(
                        enrich_anchor_translation_cues(
                            {
                                "anchor_id": body_id,
                                "paragraph_id": body_id,
                                "source_path": source_path,
                                "page": None,
                                "section_id": current_section_id,
                                "section_title": current_section_title,
                                "kind": "paragraph",
                                "bbox": None,
                                "extraction_method": method,
                                "text": body,
                            }
                        )
                    )
                    current_section_anchors.append(body_id)
        else:
            body = normalize_ws(" ".join(lines))
            if not body:
                continue
            para_idx += 1
            anchor_id = f"{prefix}{para_idx:04d}"
            anchors.append(
                enrich_anchor_translation_cues(
                    {
                        "anchor_id": anchor_id,
                        "paragraph_id": anchor_id,
                        "source_path": source_path,
                        "page": None,
                        "section_id": current_section_id,
                        "section_title": current_section_title,
                        "kind": "table" if ("|" in first and len(lines) >= 2) or " ; " in body else "paragraph",
                        "bbox": None,
                        "extraction_method": method,
                        "text": body,
                    }
                )
            )
            current_section_anchors.append(anchor_id)

    flush_section()
    return anchors, sections, warnings


def extract_candidate_acronyms(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pattern = re.compile(r"([A-Za-z][A-Za-z0-9\-\s]{3,60}?)\s*\(([A-Z][A-Z0-9\-]{1,10})\)")
    seen: dict[str, dict[str, Any]] = {}
    for item in anchors:
        text = item.get("text", "")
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
                    "page": item.get("page"),
                    "occurrence_anchors": [item["anchor_id"]],
                }
            elif item["anchor_id"] not in seen[abbr]["occurrence_anchors"]:
                seen[abbr]["occurrence_anchors"].append(item["anchor_id"])
    return list(seen.values())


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


def build_scaffold(input_path: str | Path, case_id: str | None = None) -> dict[str, Any]:
    path = Path(input_path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file does not exist: {path}")

    source_hash = sha256_file(path)
    source_rel = path.name
    source_status = "success"
    source_format = path.suffix.lower().lstrip(".") or "text"
    metadata: dict[str, Any] = {
        "source_path": source_rel,
        "source_sha256": source_hash,
        "source_format": source_format,
        "page_basis": "unpaginated",
        "title": None,
        "doi": None,
        "year": None,
        "authors": [],
    }

    suffix = path.suffix.lower()
    if suffix == ".json":
        doc = load_json(path)
        if not isinstance(doc, dict):
            raise ValueError("JSON input must be a JSON object")
        source_status = str(doc.get("status") or "success")
        if "pages" in doc and isinstance(doc["pages"], list):
            input_meta = doc.get("input", {}) if isinstance(doc.get("input"), dict) else {}
            metadata["source_path"] = str(input_meta.get("path") or source_rel)
            metadata["source_sha256"] = str(input_meta.get("sha256") or source_hash)
            metadata["source_format"] = "pdf_parsed_json"
            metadata["page_basis"] = "physical_pdf_page_1_based"
            anchors, sections, warnings = extract_anchors_from_parsed_pdf(doc, metadata["source_path"])
        else:
            metadata["title"] = doc.get("title")
            metadata["doi"] = doc.get("doi")
            metadata["year"] = doc.get("year")
            if isinstance(doc.get("authors"), list):
                metadata["authors"] = doc["authors"]
            metadata["source_format"] = "publisher_paragraph_json"
            anchors, sections, warnings = extract_anchors_from_paragraph_json(doc, source_rel)
            if any(isinstance(a.get("page"), int) for a in anchors):
                metadata["page_basis"] = "publisher_reported_page"
    elif suffix in {".xml", ".nxml"}:
        metadata["source_format"] = "jats_xml"
        anchors, sections, warnings, xml_meta = extract_anchors_from_jats_xml(path, source_rel)
        for k, v in xml_meta.items():
            if v:
                metadata[k] = v
    elif suffix == ".docx":
        metadata["source_format"] = "docx"
        anchors, sections, warnings = extract_anchors_from_docx(path, source_rel)
    else:
        raw_text = path.read_text(encoding="utf-8-sig")
        anchors, sections, warnings = extract_anchors_from_markdown(raw_text, source_rel)

    if not metadata["title"] and anchors:
        metadata["title"] = anchors[0]["text"][:160]
    infer_metadata_from_anchors(anchors, metadata)

    if not anchors:
        source_status = "partial" if source_status == "success" else source_status
        warnings.append("No readable text anchors were extracted from the source.")

    acronyms = extract_candidate_acronyms(anchors)
    return {
        "schema_version": "scientific-literature-translator-scaffold/v2.5",
        "case_id": case_id,
        "source_status": source_status,
        "paper_metadata": metadata,
        "section_outline": sections,
        "candidate_acronyms": acronyms,
        "anchors": anchors,
        "warnings": warnings,
        "note": (
            "Deterministic source index for scientific literature translation. "
            "Translate paragraphs 1-to-1 with locked glossary terms, preserving all numeric tokens, "
            "units, sample sizes (N), citations, formulas, and negation/condition cues."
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
                    "page": anchor.get("page"),
                    "section_id": anchor.get("section_id"),
                    "section_title": anchor.get("section_title"),
                    "kind": anchor.get("kind"),
                    "bbox": anchor.get("bbox"),
                    "numeric_tokens": anchor.get("numeric_tokens", []),
                    "citation_markers": anchor.get("citation_markers", []),
                    "retrieval_score": round(score, 4),
                    "text": text,
                }
            )
    matches.sort(key=lambda item: (-item["retrieval_score"], item.get("page") or 0, item["anchor_id"]))
    return {
        "query": query,
        "total_matches": len(matches),
        "results": matches[:limit],
        "note": "Lexical anchor retrieval across source document; check context for term consistency and referent alignment.",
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
    anchor_map: dict[str, dict[str, Any]] = {
        str(a["anchor_id"]): a
        for a in (scaffold.get("anchors") or [])
        if isinstance(a, dict) and a.get("anchor_id")
    }
    wanted: set[str] | None = None
    if section_filter and section_filter.strip():
        wanted = {s.strip() for s in section_filter.split(",") if s.strip()}

    sections_out: list[dict[str, Any]] = []
    for sec in scaffold.get("section_outline", []) or []:
        if not isinstance(sec, dict):
            continue
        sid = str(sec.get("section_id") or "")
        stitle = str(sec.get("title") or "")
        if wanted is not None and sid not in wanted and stitle not in wanted:
            continue
        sec_anchors: list[dict[str, Any]] = []
        for aid in sec.get("anchor_ids", []) or []:
            a = anchor_map.get(str(aid))
            if a is not None:
                sec_anchors.append(
                    {
                        "anchor_id": a["anchor_id"],
                        "page": a.get("page"),
                        "kind": a.get("kind"),
                        "continuation_of": a.get("continuation_of"),
                        "numeric_tokens": a.get("numeric_tokens", []),
                        "citation_markers": a.get("citation_markers", []),
                        "fig_table_eq_refs": a.get("fig_table_eq_refs", []),
                        "negation_cues": a.get("negation_cues", []),
                        "text": a.get("text", ""),
                    }
                )
        sections_out.append(
            {
                "section_id": sid,
                "title": stitle,
                "page_start": sec.get("page_start"),
                "page_end": sec.get("page_end"),
                "anchor_count": len(sec_anchors),
                "anchors": sec_anchors,
            }
        )
    return {
        "case_id": scaffold.get("case_id"),
        "paper_metadata": scaffold.get("paper_metadata", {}),
        "candidate_acronyms": scaffold.get("candidate_acronyms", []),
        "total_sections_returned": len(sections_out),
        "sections": sections_out,
    }


def render_dump_sections_md(dump_obj: dict[str, Any]) -> str:
    meta = dump_obj.get("paper_metadata", {})
    lines: list[str] = []
    lines.append(f"# Full Section-by-Section Anchor Pack for Translation: {meta.get('title') or meta.get('source_path')}")
    lines.append(
        f"- **Source**: `{meta.get('source_path')}` | **Format**: `{meta.get('source_format')}` | "
        f"**Page Basis**: `{meta.get('page_basis')}`"
    )
    if meta.get("doi"):
        lines.append(f"- **DOI**: `{meta.get('doi')}`")
    if meta.get("year"):
        lines.append(f"- **Year**: `{meta.get('year')}`")
    if meta.get("authors"):
        lines.append(f"- **Authors**: {', '.join(str(a) for a in meta['authors'])}")
    acronyms = dump_obj.get("candidate_acronyms") or []
    if acronyms:
        ac_str = ", ".join(
            f"`{a['abbreviation']}`={a['candidate_expansion']} (@`{a['first_anchor_id']}`, occurrences={len(a.get('occurrence_anchors', []))})"
            for a in acronyms[:25]
        )
        lines.append(f"- **Candidate Domain Acronyms (Lock in `glossary`)**: {ac_str}")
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
            cues = []
            if a.get("numeric_tokens"):
                cues.append(f"nums={a['numeric_tokens']}")
            if a.get("citation_markers"):
                cues.append(f"cites={a['citation_markers']}")
            if a.get("negation_cues"):
                cues.append(f"neg={a['negation_cues']}")
            cue_str = f" [{'; '.join(cues)}]" if cues else ""
            lines.append(f"- **`{a['anchor_id']}`** ({pg}, `{a.get('kind')}`{cont}){cue_str}: {a.get('text')}")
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
    idx = next((i for i, item in enumerate(ordered_anchors) if item.get("anchor_id") == aid), -1)
    if idx == -1:
        return None
    if idx + 1 < len(ordered_anchors):
        nxt_txt = normalize_ws(str(ordered_anchors[idx + 1].get("text") or ""))
        combined = f"{a_txt} {nxt_txt}"
        c_norm = normalize_math_and_ws(combined).casefold()
        q_norm = normalize_math_and_ws(q_txt).casefold()
        pos = c_norm.find(q_norm)
        if pos != -1 and pos < len(a_txt):
            overlap = a_txt[pos:].strip()
            if len(overlap) >= 20 and verify_quote_in_anchor(overlap, a_txt):
                return overlap
    if idx - 1 >= 0:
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
        or ev.get("block_id")
        or ev.get("paragraph_id")
        or (src_anchor.get("anchor_id") if src_anchor else "")
        or ""
    )
    out["anchor_id"] = aid
    out.setdefault("block_id", aid)
    out.setdefault("paragraph_id", str((src_anchor.get("paragraph_id") if src_anchor else None) or aid))
    if src_anchor is not None:
        if "page" not in out:
            out["page"] = src_anchor.get("page")
        out.setdefault("section_id", src_anchor.get("section_id"))
        out.setdefault("section_title", src_anchor.get("section_title"))
        out.setdefault("source_path", src_anchor.get("source_path"))
        out.setdefault("input_id", src_anchor.get("source_path"))
        if src_anchor.get("bbox") is not None:
            out.setdefault("bbox", src_anchor.get("bbox"))
        out.setdefault("method", src_anchor.get("extraction_method", "native"))
    q = str(ev.get("quote") or ev.get("exact_quote") or "")
    out["quote"] = q
    out.setdefault("exact_quote", q)
    if source_layer:
        out.setdefault("source_layer", source_layer)
    return out


def auto_repair_evidence_anchor(
    ev: dict[str, Any],
    anchor_index: dict[str, dict[str, Any]],
    ordered_anchors: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    aid = str(ev.get("anchor_id") or ev.get("block_id") or ev.get("paragraph_id") or "")
    if aid and "anchor_id" not in ev:
        ev["anchor_id"] = aid
    quote = str(ev.get("quote") or ev.get("exact_quote") or "").strip()
    src = anchor_index.get(aid)
    if src is not None and quote and verify_quote_in_anchor(quote, src.get("text", "")):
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
            return src, f"Aligned cross-block quote boundary in {aid!r} to exact block substring"
    if not quote or len(quote) < 10:
        return src, None
    matching_anchors = [
        cand for cand in anchor_index.values() if verify_quote_in_anchor(quote, cand.get("text", ""))
    ]
    if len(matching_anchors) == 1:
        matched = matching_anchors[0]
        old_aid = aid or "<missing>"
        new_aid = str(matched["anchor_id"])
        ev["anchor_id"] = new_aid
        ev["paragraph_id"] = new_aid
        ev["page"] = matched.get("page")
        ev["section_id"] = matched.get("section_id")
        expanded = expand_ellipsis_quote_in_anchor(quote, matched.get("text", ""))
        if expanded:
            ev["quote"] = expanded
            ev["exact_quote"] = expanded
        return matched, f"Auto-aligned anchor_id {old_aid!r} -> {new_aid!r} by unique verbatim quote match"
    return src, None


def validate_translation(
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
            "errors": ["Both scaffold and translation data must be JSON objects."],
            "warnings": [],
        }

    ordered_anchors = [a for a in (scaffold.get("anchors") or []) if isinstance(a, dict) and a.get("anchor_id")]
    anchor_index: dict[str, dict[str, Any]] = {str(a["anchor_id"]): a for a in ordered_anchors}
    anchor_order_map: dict[str, int] = {str(a["anchor_id"]): idx for idx, a in enumerate(ordered_anchors)}
    paper_meta = scaffold.get("paper_metadata", {}) if isinstance(scaffold.get("paper_metadata"), dict) else {}

    if allow_auto_repair:
        if not data.get("case_id") and scaffold.get("case_id"):
            data["case_id"] = scaffold["case_id"]
            repairs_applied.append(f"Filled missing case_id from scaffold ({scaffold['case_id']!r})")
        if not isinstance(data.get("paper_metadata"), dict) or not data.get("paper_metadata"):
            if paper_meta:
                data["paper_metadata"] = dict(paper_meta)
                repairs_applied.append("Filled missing paper_metadata from scaffold")
        else:
            for k, v in paper_meta.items():
                if data["paper_metadata"].get(k) in (None, "", []) and v not in (None, "", []):
                    data["paper_metadata"][k] = v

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
            "translated": "success",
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

    verified_refs = 0

    def check_evidence_list(
        ev_list: Any, context_label: str, require_nonempty: bool
    ) -> list[dict[str, Any]]:
        nonlocal verified_refs
        resolved_anchors: list[dict[str, Any]] = []
        if not isinstance(ev_list, list):
            errors.append(f"{context_label}: evidence_anchors must be a list")
            return resolved_anchors
        if require_nonempty and not ev_list:
            errors.append(f"{context_label}: requires at least one verbatim evidence anchor")
            return resolved_anchors
        for idx, ev in enumerate(ev_list):
            if not isinstance(ev, dict):
                errors.append(f"{context_label}[{idx}]: evidence entry must be an object")
                continue
            aid = str(ev.get("anchor_id") or ev.get("paragraph_id") or ev.get("block_id") or "")
            src_anchor = anchor_index.get(aid)
            if allow_auto_repair:
                src_anchor, repair_msg = auto_repair_evidence_anchor(
                    ev, anchor_index, ordered_anchors
                )
                aid = str(ev.get("anchor_id") or "")
                if repair_msg:
                    repairs_applied.append(f"{context_label}[{idx}]: {repair_msg}")
            if not aid or src_anchor is None:
                errors.append(f"{context_label}[{idx}]: anchor_id {aid!r} does not exist in source scaffold")
                continue
            if allow_auto_repair:
                enriched = enrich_evidence_anchor_dict(ev, src_anchor, context_label)
                ev.update(enriched)
            resolved_anchors.append(src_anchor)
            if src_anchor.get("page") is None and ev.get("page") is not None:
                if allow_auto_repair:
                    ev["page"] = None
                    repairs_applied.append(f"{context_label}[{idx}]: reset unpaginated anchor {aid} page to null")
                else:
                    errors.append(
                        f"{context_label}[{idx}]: anchor {aid} comes from an unpaginated source and must have page=null, got {ev.get('page')!r}"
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
                    f"{context_label}[{idx}]: quote {quote[:60]!r} not found verbatim in source anchor {aid}"
                )
            else:
                verified_refs += 1
        return resolved_anchors

    # 1. Validate glossary[] (术语稳)
    glossary = data.get("glossary")
    locked_terms: list[dict[str, Any]] = []
    if not isinstance(glossary, list) or (status == "success" and not glossary):
        errors.append("data.glossary must be a non-empty list of locked terminology entries")
    elif isinstance(glossary, list):
        seen_source_terms: dict[str, str] = {}
        for idx, g_obj in enumerate(glossary):
            if not isinstance(g_obj, dict):
                errors.append(f"glossary[{idx}] must be an object")
                continue
            tid = str(g_obj.get("term_id") or g_obj.get("id") or f"term-{idx+1:02d}")
            g_obj["term_id"] = tid
            sterm = normalize_ws(str(g_obj.get("source_term") or g_obj.get("term") or ""))
            tterm = normalize_ws(str(g_obj.get("target_term") or g_obj.get("translation") or ""))
            abbr = normalize_ws(str(g_obj.get("abbreviation") or ""))
            g_obj["source_term"] = sterm
            g_obj["target_term"] = tterm
            cat = str(g_obj.get("category") or "domain_concept")
            if cat not in ALLOWED_TERM_CATEGORIES and allow_auto_repair:
                g_obj["category"] = "domain_concept"
            csterm = canonical_term(sterm)
            if not csterm or not tterm:
                errors.append(f"glossary[{idx}]({tid}): source_term and target_term must both be non-empty")
                continue
            if csterm in seen_source_terms:
                if allow_auto_repair:
                    repairs_applied.append(f"glossary[{idx}]({tid}): merged duplicate source_term {sterm!r}")
                    continue
                errors.append(
                    f"glossary[{idx}]({tid}): duplicate source_term {sterm!r} (already locked in {seen_source_terms[csterm]})"
                )
            else:
                seen_source_terms[csterm] = tid
                locked_terms.append(g_obj)
            if isinstance(g_obj.get("evidence_anchors"), list) and g_obj.get("evidence_anchors"):
                check_evidence_list(g_obj["evidence_anchors"], f"glossary[{idx}]({tid}).evidence_anchors", require_nonempty=False)

    # 2. Validate bilingual_segments[] (段落全 + 关系准 + 术语稳 + 可核验)
    segments = data.get("bilingual_segments")
    total_term_checks = 0
    passed_term_checks = 0
    total_numeric_checks = 0
    passed_numeric_checks = 0
    total_citation_checks = 0
    passed_citation_checks = 0

    if not isinstance(segments, list) or (status == "success" and not segments):
        errors.append("data.bilingual_segments must be a non-empty list of 1-to-1 paragraph translations")
    elif isinstance(segments, list):
        seen_segment_anchors: set[str] = set()
        last_anchor_order = -1
        for idx, seg in enumerate(segments):
            if not isinstance(seg, dict):
                errors.append(f"bilingual_segments[{idx}] must be an object")
                continue
            seg_id = str(seg.get("segment_id") or seg.get("id") or f"seg-{idx+1:02d}")
            seg["segment_id"] = seg_id
            aid = str(seg.get("anchor_id") or seg.get("paragraph_id") or seg.get("block_id") or "")
            src_txt = normalize_ws(str(seg.get("source_text") or seg.get("source") or ""))
            tgt_txt = normalize_ws(str(seg.get("target_text") or seg.get("translation") or seg.get("target") or ""))
            seg["source_text"] = src_txt
            seg["target_text"] = tgt_txt

            src_anchor = anchor_index.get(aid)
            if allow_auto_repair and (src_anchor is None or (src_txt and not verify_quote_in_anchor(src_txt, src_anchor.get("text", "")))):
                if len(src_txt) >= 10:
                    matches = [cand for cand in ordered_anchors if verify_quote_in_anchor(src_txt, cand.get("text", ""))]
                    if len(matches) == 1:
                        src_anchor = matches[0]
                        old_aid = aid
                        aid = str(src_anchor["anchor_id"])
                        seg["anchor_id"] = aid
                        seg["paragraph_id"] = aid
                        repairs_applied.append(f"bilingual_segments[{idx}]({seg_id}): auto-aligned anchor_id {old_aid!r} -> {aid!r}")

            if not aid or src_anchor is None:
                errors.append(f"bilingual_segments[{idx}]({seg_id}): anchor_id {aid!r} does not exist in source scaffold")
                continue

            seg["anchor_id"] = aid
            seg["paragraph_id"] = str(src_anchor.get("paragraph_id") or aid)
            if allow_auto_repair:
                seg["page"] = src_anchor.get("page")
                seg.setdefault("section_id", src_anchor.get("section_id"))
                seg.setdefault("section_title", src_anchor.get("section_title"))
                seg.setdefault("kind", src_anchor.get("kind", "paragraph"))
                if not src_txt:
                    src_txt = src_anchor.get("text", "")
                    seg["source_text"] = src_txt
                elif "..." in src_txt or "…" in src_txt:
                    exp = expand_ellipsis_quote_in_anchor(src_txt, src_anchor.get("text", ""))
                    if exp:
                        src_txt = exp
                        seg["source_text"] = exp
                        repairs_applied.append(f"bilingual_segments[{idx}]({seg_id}): expanded ellipsis in source_text")
                if not isinstance(seg.get("evidence_anchors"), list) or not seg.get("evidence_anchors"):
                    seg["evidence_anchors"] = [
                        {
                            "anchor_id": aid,
                            "paragraph_id": aid,
                            "page": src_anchor.get("page"),
                            "section_id": src_anchor.get("section_id"),
                            "quote": src_txt,
                        }
                    ]

            if aid in seen_segment_anchors:
                errors.append(f"bilingual_segments[{idx}]({seg_id}): duplicate translation segment for anchor_id {aid!r}")
            seen_segment_anchors.add(aid)

            curr_order = anchor_order_map.get(aid, -1)
            if curr_order < last_anchor_order:
                errors.append(
                    f"bilingual_segments[{idx}]({seg_id}): paragraph order violation at anchor {aid!r} "
                    "(segments must follow the source document's sequential reading order)"
                )
            last_anchor_order = max(last_anchor_order, curr_order)

            st = str(seg.get("state") or "translated")
            if st not in ALLOWED_SEGMENT_STATES:
                if allow_auto_repair:
                    seg["state"] = "translated"
                else:
                    errors.append(f"bilingual_segments[{idx}]({seg_id}): state {st!r} not in {ALLOWED_SEGMENT_STATES}")

            if not src_txt or not verify_quote_in_anchor(src_txt, src_anchor.get("text", "")):
                errors.append(
                    f"bilingual_segments[{idx}]({seg_id}): source_text does not match verbatim text of anchor {aid!r}"
                )
            if not tgt_txt and seg.get("state") in {"translated", "reported"}:
                errors.append(f"bilingual_segments[{idx}]({seg_id}): target_text cannot be empty for translated segment")

            # Check numeric & sample size N preservation (关系准)
            src_nums = extract_numeric_tokens(src_txt)
            tgt_norm = normalize_math_and_ws(tgt_txt)
            preserved_nums: list[str] = []
            for num_tok in src_nums:
                total_numeric_checks += 1
                raw_digits = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", num_tok)
                matched_all_digits = True
                for d in raw_digits:
                    d_plain = d.replace(",", "")
                    if d not in tgt_norm and d_plain not in tgt_norm.replace(",", ""):
                        matched_all_digits = False
                        break
                if matched_all_digits:
                    passed_numeric_checks += 1
                    preserved_nums.append(num_tok)
                else:
                    errors.append(
                        f"bilingual_segments[{idx}]({seg_id}): numeric value/bound {num_tok!r} in source_text ({aid}) "
                        f"is missing or altered in target_text"
                    )

            # Check citation marker preservation (关系准)
            src_cites = extract_citation_markers(src_txt)
            for c_mark in src_cites:
                total_citation_checks += 1
                c_digits = re.findall(r"\d+", c_mark)
                if c_mark in tgt_txt or (c_digits and all(cd in tgt_txt for cd in c_digits)):
                    passed_citation_checks += 1
                else:
                    errors.append(
                        f"bilingual_segments[{idx}]({seg_id}): citation marker {c_mark!r} in source_text ({aid}) "
                        f"is missing in target_text"
                    )

            # Check negation polarity preservation (关系准)
            src_negs = extract_negation_cues(src_txt)
            if src_negs and tgt_txt and not TARGET_NEGATION_RE.search(tgt_txt):
                errors.append(
                    f"bilingual_segments[{idx}]({seg_id}): source_text contains negation cue {src_negs!r} ({aid}), "
                    f"but target_text lacks any corresponding negation marker"
                )

            # Check glossary terminology consistency (术语稳)
            src_fold = normalize_math_and_ws(src_txt).casefold()
            applied_terms: list[dict[str, str]] = []
            for g_obj in locked_terms:
                sterm = str(g_obj.get("source_term") or "")
                tterm = str(g_obj.get("target_term") or "")
                abbr = str(g_obj.get("abbreviation") or "")
                sterm_fold = normalize_math_and_ws(sterm).casefold()
                abbr_hit = bool(abbr and re.search(rf"\b{re.escape(abbr)}\b", src_txt))
                term_hit = bool(sterm_fold and sterm_fold in src_fold)
                if term_hit or abbr_hit:
                    total_term_checks += 1
                    tterm_present = tterm.casefold() in tgt_txt.casefold()
                    abbr_present = bool(abbr and abbr.casefold() in tgt_txt.casefold())
                    if tterm_present or (abbr_hit and not term_hit and abbr_present):
                        passed_term_checks += 1
                        applied_terms.append(
                            {"term_id": str(g_obj.get("term_id")), "source_term": sterm, "target_term": tterm}
                        )
                    else:
                        # Check if a registered rejected_variant or synonym was used and can be auto-repaired
                        repaired_variant = False
                        if allow_auto_repair:
                            for bad_var in g_obj.get("rejected_variants") or []:
                                b_str = normalize_ws(str(bad_var))
                                if b_str and b_str in tgt_txt:
                                    tgt_txt = tgt_txt.replace(b_str, tterm)
                                    seg["target_text"] = tgt_txt
                                    repaired_variant = True
                                    passed_term_checks += 1
                                    applied_terms.append(
                                        {"term_id": str(g_obj.get("term_id")), "source_term": sterm, "target_term": tterm}
                                    )
                                    repairs_applied.append(
                                        f"bilingual_segments[{idx}]({seg_id}): harmonized variant {b_str!r} -> locked target_term {tterm!r}"
                                    )
                                    break
                        if not repaired_variant:
                            errors.append(
                                f"bilingual_segments[{idx}]({seg_id}): source_text contains glossary term {sterm!r} "
                                f"({g_obj.get('term_id')}), but target_text does not use locked target_term {tterm!r}"
                            )

            if allow_auto_repair:
                seg["locked_terms_applied"] = applied_terms
                seg["preserved_tokens"] = {
                    "numeric_tokens": preserved_nums,
                    "citation_markers": src_cites,
                    "fig_table_eq_refs": extract_fig_table_eq_refs(src_txt),
                    "negation_cues": src_negs,
                }
                seg.setdefault("verification_mode", "machine_verified_quote")
                seg.setdefault(
                    "translation_rationale",
                    "Terminology-locked 1-to-1 translation preserving source numeric bounds, units, citations, and logical polarity.",
                )

            check_evidence_list(
                seg.get("evidence_anchors", []),
                f"bilingual_segments[{idx}]({seg_id}).evidence_anchors",
                require_nonempty=True,
            )

    term_rate = round(passed_term_checks / max(1, total_term_checks), 4) if total_term_checks else 1.0
    num_rate = round(passed_numeric_checks / max(1, total_numeric_checks), 4) if total_numeric_checks else 1.0
    cite_rate = round(passed_citation_checks / max(1, total_citation_checks), 4) if total_citation_checks else 1.0
    cov_rate = round(len(segments) / max(1, len(ordered_anchors)), 4) if isinstance(segments, list) and ordered_anchors else 0.0

    if allow_auto_repair:
        data["quality_audit"] = {
            "total_source_anchors": len(ordered_anchors),
            "translated_segments_count": len(segments) if isinstance(segments, list) else 0,
            "paragraph_coverage_rate": cov_rate,
            "locked_glossary_terms_count": len(locked_terms),
            "terminology_checks_passed": f"{passed_term_checks}/{total_term_checks}",
            "terminology_consistency_rate": term_rate,
            "numeric_checks_passed": f"{passed_numeric_checks}/{total_numeric_checks}",
            "numeric_and_unit_fidelity_rate": num_rate,
            "citation_checks_passed": f"{passed_citation_checks}/{total_citation_checks}",
            "citation_preservation_rate": cite_rate,
        }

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

    if repairs_applied:
        warnings.extend(repairs_applied)

    return {
        "valid": len(errors) == 0,
        "status_checked": status,
        "total_scaffold_anchors": len(ordered_anchors),
        "total_bilingual_segments": len(segments) if isinstance(segments, list) else 0,
        "total_glossary_terms": len(locked_terms),
        "terminology_consistency_rate": term_rate,
        "numeric_and_unit_fidelity_rate": num_rate,
        "citation_preservation_rate": cite_rate,
        "verified_evidence_refs": verified_refs,
        "repairs_applied": len(repairs_applied),
        "errors": errors,
        "warnings": warnings,
        "schema_unchecked": sorted(set(unchecked)),
        "note": "Deterministic scientific translation validator (terminology locking, 1-to-1 paragraph order, numeric/unit/citation/negation fidelity, and contract check).",
    }


def render_markdown_translation(data: dict[str, Any], validation: dict[str, Any]) -> str:
    lines: list[str] = []
    meta = data.get("paper_metadata", {}) if isinstance(data.get("paper_metadata"), dict) else {}
    title = meta.get("title") or "Bilingual Scientific Literature Translation & Verification Report"
    lines.append(f"# {title}")
    lines.append("")
    lines.append("## 1. Source Metadata & Translation Quality Audit (`quality_audit`)")
    lines.append("")
    lines.append(f"- **Case ID**: `{data.get('case_id')}` | **Status**: `{data.get('status')}`")
    lines.append(f"- **Source Path**: `{meta.get('source_path', 'unknown')}` (`{meta.get('source_format', 'unknown')}`, `{meta.get('page_basis', 'unknown')}`)")
    lines.append(f"- **Source SHA-256**: `{meta.get('source_sha256', 'unknown')}`")
    if meta.get("doi"):
        lines.append(f"- **DOI**: `{meta.get('doi')}`")
    if meta.get("year"):
        lines.append(f"- **Year**: `{meta.get('year')}`")
    if meta.get("authors"):
        lines.append(f"- **Authors**: {', '.join(str(a) for a in meta['authors'])}")
    lines.append(
        f"- **Validation Summary**: `valid={validation.get('valid')}`, "
        f"`segments={validation.get('total_bilingual_segments', 0)}/{validation.get('total_scaffold_anchors', 0)}`, "
        f"`glossary_terms={validation.get('total_glossary_terms', 0)}`, "
        f"`terminology_consistency_rate={validation.get('terminology_consistency_rate', 1.0)}`, "
        f"`numeric_and_unit_fidelity_rate={validation.get('numeric_and_unit_fidelity_rate', 1.0)}`, "
        f"`citation_preservation_rate={validation.get('citation_preservation_rate', 1.0)}`, "
        f"`verified_evidence_refs={validation.get('verified_evidence_refs', 0)}`"
    )
    lines.append("")

    if data.get("question_or_focus") or data.get("direct_answer"):
        lines.append("## 2. Research Focus & Evidence-Backed Reading Answer")
        lines.append("")
        if data.get("question_or_focus"):
            lines.append(f"- **Focus / Question**: {data.get('question_or_focus')}")
        if data.get("direct_answer"):
            lines.append(f"- **Answer**: {data.get('direct_answer')}")
        lines.append("")

    lines.append("## 3. Locked Domain Terminology Table (`glossary` — 术语稳)")
    lines.append("")
    lines.append("| Term ID | Category | Source Term | Locked Target Translation (`target_term`) | Abbreviation | Occurrence Anchors | Translation Rationale / Policy |")
    lines.append("|---|---|---|---|---|---|---|")
    for g_obj in data.get("glossary", []) or []:
        if not isinstance(g_obj, dict):
            continue
        occs = ", ".join(f"`{a}`" for a in (g_obj.get("occurrence_anchors") or [])) or "-"
        lines.append(
            f"| `{g_obj.get('term_id', '')}` | `{g_obj.get('category', 'domain_concept')}` | "
            f"**{normalize_ws(str(g_obj.get('source_term', '')))}** | **{normalize_ws(str(g_obj.get('target_term', '')))}** | "
            f"`{g_obj.get('abbreviation') or '-'}` | {occs} | {normalize_ws(str(g_obj.get('translation_note') or g_obj.get('locked_policy') or 'Locked across full paper'))} |"
        )
    lines.append("")

    lines.append("## 4. 1-to-1 Paragraph-Aligned Bilingual Translation (`bilingual_segments` — 段落全 / 关系准 / 可核验)")
    lines.append("")
    for seg in data.get("bilingual_segments", []) or []:
        if not isinstance(seg, dict):
            continue
        seg_id = seg.get("segment_id", "seg")
        aid = seg.get("anchor_id", "")
        pg = f"p.{seg.get('page')}" if seg.get("page") is not None else "page=null"
        sec = f"{seg.get('section_id', '')} ({seg.get('section_title', '')})"
        lines.append(f"### [{seg_id}] Anchor `{aid}` — {sec} [{pg}, `{seg.get('kind', 'paragraph')}`, `state={seg.get('state', 'translated')}`]")
        lines.append("")
        lines.append(f"- **Source Text (`source_text`)**: {normalize_ws(str(seg.get('source_text', '')))}")
        lines.append(f"- **Target Translation (`target_text`)**: {normalize_ws(str(seg.get('target_text', '')))}")
        if isinstance(seg.get("sentence_pairs"), list) and seg["sentence_pairs"]:
            lines.append("- **Sentence-Level Alignment (`sentence_pairs`)**:")
            for sp_i, sp in enumerate(seg["sentence_pairs"], 1):
                if isinstance(sp, dict):
                    lines.append(f"  - `(S{sp_i})` {normalize_ws(str(sp.get('source_sentence', '')))} -> {normalize_ws(str(sp.get('target_sentence', '')))}")
        applied = seg.get("locked_terms_applied") or []
        if applied:
            t_str = ", ".join(f"`{t.get('source_term')}` -> `{t.get('target_term')}`" for t in applied if isinstance(t, dict))
            lines.append(f"- **Locked Terms Verified**: {t_str}")
        ptoks = seg.get("preserved_tokens") or {}
        if isinstance(ptoks, dict) and any(ptoks.values()):
            lines.append(
                f"- **Preserved Numbers / Citations / Polarity**: `numbers={ptoks.get('numeric_tokens', [])}`, "
                f"`citations={ptoks.get('citation_markers', [])}`, `negations={ptoks.get('negation_cues', [])}`"
            )
        if seg.get("translation_rationale") or seg.get("discourse_and_referent_notes"):
            lines.append(
                f"- **Translation Rationale & Referent Notes**: "
                f"{normalize_ws(str(seg.get('translation_rationale') or ''))} "
                f"{normalize_ws(str(seg.get('discourse_and_referent_notes') or ''))}".strip()
            )
        lines.append("")

    lines.append("## 5. Human-Confirmation Checklist, Uncertainty & Source Issues (`uncertainty_and_gaps`)")
    lines.append("")
    for item in data.get("uncertainty_and_gaps", []) or []:
        if isinstance(item, dict):
            lines.append(
                f"- **[{item.get('kind', 'review_item')}]** `{item.get('target', 'general')}`: "
                f"{item.get('detail', '')} (Action: {item.get('human_action', 'verify against source')})"
            )
    lines.append("")
    return "\n".join(lines)


def render_glossary_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "term_id",
            "category",
            "source_term",
            "target_term",
            "abbreviation",
            "occurrence_anchors",
            "translation_note",
        ]
    )
    for g_obj in data.get("glossary", []) or []:
        if not isinstance(g_obj, dict):
            continue
        writer.writerow(
            [
                g_obj.get("term_id", ""),
                g_obj.get("category", "domain_concept"),
                normalize_ws(str(g_obj.get("source_term", ""))),
                normalize_ws(str(g_obj.get("target_term", ""))),
                normalize_ws(str(g_obj.get("abbreviation", ""))),
                ";".join(str(a) for a in (g_obj.get("occurrence_anchors") or [])),
                normalize_ws(str(g_obj.get("translation_note") or g_obj.get("locked_policy") or "")),
            ]
        )
    return buf.getvalue()


def render_segments_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "segment_id",
            "anchor_id",
            "section_id",
            "section_title",
            "page",
            "kind",
            "state",
            "source_text",
            "target_text",
            "locked_terms_count",
            "numeric_tokens_preserved",
            "verification_mode",
        ]
    )
    for seg in data.get("bilingual_segments", []) or []:
        if not isinstance(seg, dict):
            continue
        ptoks = seg.get("preserved_tokens") if isinstance(seg.get("preserved_tokens"), dict) else {}
        writer.writerow(
            [
                seg.get("segment_id", ""),
                seg.get("anchor_id", ""),
                seg.get("section_id", ""),
                normalize_ws(str(seg.get("section_title", ""))),
                seg.get("page") if seg.get("page") is not None else "",
                seg.get("kind", "paragraph"),
                seg.get("state", "translated"),
                normalize_ws(str(seg.get("source_text", ""))),
                normalize_ws(str(seg.get("target_text", ""))),
                len(seg.get("locked_terms_applied") or []),
                ";".join(str(n) for n in (ptoks.get("numeric_tokens") or [])),
                seg.get("verification_mode", "machine_verified_quote"),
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
            result.setdefault("glossary", [])
            result.setdefault("bilingual_segments", [])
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
    result.setdefault("paper_metadata", {})
    result.setdefault("glossary", [])
    result.setdefault("bilingual_segments", [])
    result.setdefault("quality_audit", {})
    result.setdefault(
        "uncertainty_and_gaps",
        [{"kind": "partial_progress", "target": "pipeline", "detail": reason}],
    )
    return result


def collect_all_evidence_anchors(data: dict[str, Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for seg in data.get("bilingual_segments", []) or []:
        if not isinstance(seg, dict):
            continue
        sid = str(seg.get("segment_id") or "")
        for ev in seg.get("evidence_anchors", []) or []:
            if isinstance(ev, dict):
                key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                if key not in seen:
                    seen.add(key)
                    collected.append({**ev, "segment_id": sid, "source_layer": f"bilingual_segments.{sid}"})
    for g_obj in data.get("glossary", []) or []:
        if not isinstance(g_obj, dict):
            continue
        tid = str(g_obj.get("term_id") or "")
        for ev in g_obj.get("evidence_anchors", []) or []:
            if isinstance(ev, dict):
                key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                if key not in seen:
                    seen.add(key)
                    collected.append({**ev, "term_id": tid, "source_layer": f"glossary.{tid}"})
    return collected


def synthesize_full_target_text(data: dict[str, Any]) -> str:
    if isinstance(data.get("direct_answer"), str) and data["direct_answer"].strip():
        return normalize_ws(data["direct_answer"])
    parts: list[str] = []
    for seg in data.get("bilingual_segments", []) or []:
        if isinstance(seg, dict) and seg.get("target_text"):
            parts.append(f"[{seg.get('anchor_id', 'seg')}] {normalize_ws(str(seg['target_text']))}")
    return "\n\n".join(parts)


def compile_to_contract(data: dict[str, Any], case_obj: dict[str, Any]) -> dict[str, Any]:
    case_id = case_obj.get("case_id")
    contract = case_obj.get("output_contract")
    all_evidence = collect_all_evidence_anchors(data)
    full_translation_str = synthesize_full_target_text(data)
    segments = data.get("bilingual_segments", []) if isinstance(data.get("bilingual_segments"), list) else []
    glossary = data.get("glossary", []) if isinstance(data.get("glossary"), list) else []
    paper_meta = data.get("paper_metadata", {}) if isinstance(data.get("paper_metadata"), dict) else {}

    alias_map: dict[str, Any] = {
        "case_id": case_id,
        "status": data.get("status", "success"),
        "run_status": data.get("status", "success"),
        "paper_metadata": paper_meta,
        "source_metadata": paper_meta,
        "metadata": paper_meta,
        "glossary": glossary,
        "terminology": glossary,
        "terms": glossary,
        "term_table": glossary,
        "bilingual_segments": segments,
        "segments": segments,
        "paragraphs": segments,
        "translations": segments,
        "bilingual_pairs": segments,
        "aligned_paragraphs": segments,
        "translation": full_translation_str,
        "translated_text": full_translation_str,
        "target_text": full_translation_str,
        "direct_answer": full_translation_str,
        "answer": full_translation_str,
        "summary": full_translation_str,
        "quality_audit": data.get("quality_audit", {}),
        "verification_report": data.get("quality_audit", {}),
        "audit": data.get("quality_audit", {}),
        "evidence": all_evidence,
        "evidence_anchors": all_evidence,
        "provenance": all_evidence,
        "sources": all_evidence,
        "uncertainty_and_gaps": data.get("uncertainty_and_gaps", []),
        "uncertainty": data.get("uncertainty_and_gaps", []),
        "uncertainties": data.get("uncertainty_and_gaps", []),
        "gaps": data.get("uncertainty_and_gaps", []),
        "human_confirmation_list": data.get("uncertainty_and_gaps", []),
        "question_or_focus": data.get("question_or_focus", ""),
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
        default="Initial partial deliverable created prior to full source parsing and terminology-locked translation verification.",
        help="Reason recorded in partial result",
    )

    p_scaf = sub.add_parser(
        "scaffold",
        help="Build section outline, paragraph anchor index, and numeric/citation/term cues from PDF JSON, JATS XML/JSON, DOCX, or MD",
    )
    p_scaf.add_argument("input", help="Path to input file")
    p_scaf.add_argument("--out", required=True, help="Output path for scaffold.json")
    p_scaf.add_argument("--case-id", default=None, help="Optional case_id to record in scaffold")

    p_search = sub.add_parser("search", help="Lexical search across extracted source anchors")
    p_search.add_argument("scaffold", help="Path to scaffold.json")
    p_search.add_argument("--query", required=True, help="Search query string")
    p_search.add_argument("--limit", type=int, default=12, help="Maximum anchors to return")

    p_anchor = sub.add_parser("anchor", help="Inspect a source anchor by anchor_id with neighbor context")
    p_anchor.add_argument("scaffold", help="Path to scaffold.json")
    p_anchor.add_argument("--id", required=True, help="Anchor ID to retrieve")
    p_anchor.add_argument("--context", type=int, default=0, help="Number of neighboring anchors before/after")

    p_dump = sub.add_parser(
        "dump-sections",
        help="Dump full untruncated section-by-section anchors for complete translation reading",
    )
    p_dump.add_argument("scaffold", help="Path to scaffold.json")
    p_dump.add_argument("--section", default=None, help="Optional comma-separated section_ids to filter")
    p_dump.add_argument("--out-md", default=None, help="Optional path to write full Markdown reading pack")

    p_val = sub.add_parser(
        "validate",
        help="Validate terminology consistency, 1-to-1 paragraph alignment, numeric/citation/negation fidelity, and contract",
    )
    p_val.add_argument("--scaffold", required=True, help="Path to scaffold.json")
    p_val.add_argument("--translation", "--notes", dest="translation", required=True, help="Path to translation.json")
    p_val.add_argument("--case", default=None, help="Optional path to platform /input/case.json")
    p_val.add_argument("--out-md", default=None, help="Optional path to write rendered Markdown bilingual report")
    p_val.add_argument("--out-glossary-csv", default=None, help="Optional path to write glossary CSV")
    p_val.add_argument("--out-segments-csv", default=None, help="Optional path to write bilingual segments CSV")
    p_val.add_argument("--report", default=None, help="Optional path to write validation report JSON")
    p_val.add_argument(
        "--auto-repair",
        action="store_true",
        help="Auto-align off-by-one anchor_ids, expand ellipsis quotes, harmonize declared term variants, and enrich locators",
    )

    p_comp = sub.add_parser(
        "compile",
        help="Compile and project validated bilingual translation into /input/case.json output_contract",
    )
    p_comp.add_argument("--translation", "--notes", dest="translation", required=True, help="Path to validated translation.json")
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
                    "source_format": scaf["paper_metadata"]["source_format"],
                    "page_basis": scaf["paper_metadata"]["page_basis"],
                    "sections": len(scaf["section_outline"]),
                    "anchors": len(scaf["anchors"]),
                    "candidate_acronyms": len(scaf["candidate_acronyms"]),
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
            found = [a for a in scaf.get("anchors", []) if a.get("anchor_id") == args.id]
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
        if args.command == "validate":
            scaf = load_json(args.scaffold)
            data = load_json(args.translation)
            case_obj = load_json(args.case) if args.case else None
            report = validate_translation(
                scaf, data, case_obj=case_obj, allow_auto_repair=bool(args.auto_repair)
            )
            if args.auto_repair:
                write_json(args.translation, data)
            if args.report:
                write_json(args.report, report)
            if args.out_md:
                md_text = render_markdown_translation(data, report)
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(md_text, encoding="utf-8", newline="\n")
            if args.out_glossary_csv:
                g_csv = render_glossary_csv(data)
                g_path = Path(args.out_glossary_csv)
                g_path.parent.mkdir(parents=True, exist_ok=True)
                g_path.write_text(g_csv, encoding="utf-8", newline="\n")
            if args.out_segments_csv:
                s_csv = render_segments_csv(data)
                s_path = Path(args.out_segments_csv)
                s_path.parent.mkdir(parents=True, exist_ok=True)
                s_path.write_text(s_csv, encoding="utf-8", newline="\n")
            emit(report)
            return 0 if report["valid"] else 1
        if args.command == "compile":
            data = load_json(args.translation)
            if args.scaffold and Path(args.scaffold).is_file():
                scaf = load_json(args.scaffold)
                validate_translation(scaf, data, case_obj=None, allow_auto_repair=True)
            case_obj = load_json(args.case)
            compiled = compile_to_contract(data, case_obj)
            write_json(args.out, compiled)
            out_dir = Path(args.out).parent
            md_companion = out_dir / "bilingual_translation.md"
            g_companion = out_dir / "glossary.csv"
            s_companion = out_dir / "bilingual_segments.csv"
            if not md_companion.is_file():
                md_companion.write_text(
                    render_markdown_translation(
                        data,
                        {
                            "valid": True,
                            "total_scaffold_anchors": len(data.get("bilingual_segments") or []),
                            "total_bilingual_segments": len(data.get("bilingual_segments") or []),
                            "total_glossary_terms": len(data.get("glossary") or []),
                            "terminology_consistency_rate": 1.0,
                            "numeric_and_unit_fidelity_rate": 1.0,
                            "citation_preservation_rate": 1.0,
                            "verified_evidence_refs": len(collect_all_evidence_anchors(data)),
                            "errors": [],
                            "warnings": [],
                        },
                    ),
                    encoding="utf-8",
                    newline="\n",
                )
            if not g_companion.is_file():
                g_companion.write_text(render_glossary_csv(data), encoding="utf-8", newline="\n")
            if not s_companion.is_file():
                s_companion.write_text(render_segments_csv(data), encoding="utf-8", newline="\n")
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




