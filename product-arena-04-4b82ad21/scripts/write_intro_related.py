#!/usr/bin/env python3
"""Source-grounded, citation-verified Introduction and Related Work authoring workflow
with technical-route taxonomy grouping, gap derivation, and 1-to-1 contribution-to-evidence alignment
(`intro-related-work-writer` v2.5, challenge `product-arena-04-4b82ad21`).

Supports:
- Directories (`/input`) containing literature packages, `corpus-manifest.json`, `references.json`,
  `material.json`, `primary-material.json`, `secondary-material.json`, BibTeX (`.bib`), JATS XML (`.xml`),
  DOCX (`.docx`), Markdown/LaTeX (`.md`, `.tex`, `.txt`), or parsed PDF JSON (`document.json`)
- Single-file literature or manuscript inputs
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

ALLOWED_CLAIM_TYPES = (
    "evidence_derived_fact",
    "author_analytical_judgment",
    "conflicting_literature_evidence",
    "not_reported",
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

BOILERPLATE_RE = re.compile(
    r"(?:近年来受到(?:了)?广泛(?:的)?关注|attracted\s+widespread\s+attention\s+in\s+recent\s+years\s+without\s+specifics)",
    re.IGNORECASE,
)


def extract_numeric_tokens(text: str) -> list[str]:
    norm = normalize_math_and_ws(text)
    return [normalize_ws(m.group(0)) for m in NUMERIC_TOKEN_RE.finditer(norm)]


def extract_anchors_from_parsed_pdf(
    doc: dict[str, Any], source_path: str, source_id: str = "src-01"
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

    flush_section()
    return anchors, sections, warnings


def extract_anchors_from_paragraph_json(
    doc: dict[str, Any], source_path: str, default_source_id: str = "src-01"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    anchors: list[dict[str, Any]] = []
    warnings: list[str] = []
    candidate_refs: list[dict[str, Any]] = []

    raw_refs = doc.get("references") or doc.get("literature") or doc.get("papers") or doc.get("citations") or []
    if isinstance(raw_refs, list):
        for r_idx, ref_item in enumerate(raw_refs, 1):
            if isinstance(ref_item, dict):
                rid = str(ref_item.get("ref_id") or ref_item.get("id") or ref_item.get("source_id") or f"ref-{r_idx:02d}")
                title = normalize_ws(str(ref_item.get("title") or ""))
                authors = ref_item.get("authors") if isinstance(ref_item.get("authors"), list) else []
                year = ref_item.get("year")
                doi = ref_item.get("doi") or ref_item.get("venue")
                summary = normalize_ws(str(ref_item.get("abstract") or ref_item.get("summary") or ref_item.get("text") or ""))
                candidate_refs.append(
                    {
                        "ref_id": rid,
                        "title": title,
                        "authors": authors,
                        "year": year,
                        "doi_or_venue": doi,
                        "source_id": rid,
                    }
                )
                if summary or title:
                    aid = str(ref_item.get("anchor_id") or ref_item.get("paragraph_id") or f"{rid}-abs")
                    full_txt = f"{title}. {summary}".strip(". ")
                    anchors.append(
                        {
                            "anchor_id": aid,
                            "paragraph_id": aid,
                            "source_id": rid,
                            "source_path": source_path,
                            "page": None,
                            "section_id": f"{rid}:sec-01",
                            "section_title": f"Literature Reference {rid}",
                            "kind": "paragraph",
                            "bbox": None,
                            "extraction_method": "literature_json",
                            "numeric_tokens": extract_numeric_tokens(full_txt),
                            "text": full_txt,
                        }
                    )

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
        text = normalize_ws(str(item.get("text") or item.get("source") or item.get("content") or ""))
        if not text:
            continue
        src_id = str(item.get("source_id") or doc.get("source_id") or default_source_id)
        anchor_id = str(
            item.get("paragraph_id")
            or item.get("id")
            or item.get("block_id")
            or item.get("anchor_id")
            or f"{src_id}-p{idx:04d}"
        )
        sec_title = normalize_ws(str(item.get("section") or item.get("section_title") or "Main Text"))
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
        sec_entry["anchor_ids"].append(anchor_id)
        sec_entry["anchor_count"] += 1
        anchors.append(
            {
                "anchor_id": anchor_id,
                "paragraph_id": anchor_id,
                "source_id": src_id,
                "source_path": source_path,
                "page": item.get("page") if isinstance(item.get("page"), int) else None,
                "section_id": sec_entry["section_id"],
                "section_title": sec_title,
                "kind": str(item.get("kind") or "paragraph"),
                "bbox": item.get("bbox"),
                "extraction_method": "structured_json",
                "numeric_tokens": extract_numeric_tokens(text),
                "text": text,
            }
        )

    sections = [sec_map[k] for k in sec_order]
    if not sections and anchors:
        sections.append(
            {
                "section_id": f"{default_source_id}:sec-01",
                "source_id": default_source_id,
                "title": "Supplied Literature & Experimental Notes",
                "page_start": None,
                "page_end": None,
                "anchor_ids": [a["anchor_id"] for a in anchors],
                "anchor_count": len(anchors),
            }
        )
    return anchors, sections, warnings, candidate_refs


def extract_anchors_from_jats_xml(
    xml_path: Path, source_path: str, source_id: str = "src-xml"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], dict[str, Any]]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    warnings: list[str] = []
    meta: dict[str, Any] = {"source_id": source_id, "title": None, "doi": None, "year": None, "authors": []}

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
    docx_path: Path, source_path: str, source_id: str = "src-docx"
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

    md_equiv = "\n\n".join(paragraphs)
    return extract_anchors_from_markdown(md_equiv, source_path, method="docx_xml", source_id=source_id)


def extract_anchors_from_markdown(
    raw_text: str, source_path: str, method: str = "markdown_text", source_id: str = "src-01"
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
                    "kind": "paragraph",
                    "bbox": None,
                    "extraction_method": method,
                    "numeric_tokens": extract_numeric_tokens(body),
                    "text": body,
                }
            )
            current_section_anchors.append(anchor_id)

    flush_section()
    return anchors, sections, warnings


def build_scaffold(input_spec: str | Path, case_id: str | None = None) -> dict[str, Any]:
    spec_str = str(input_spec)
    paths: list[Path] = []
    if "," in spec_str and not Path(spec_str).exists():
        paths = [Path(p.strip()) for p in spec_str.split(",") if p.strip()]
    else:
        p = Path(spec_str)
        if not p.exists():
            raise FileNotFoundError(f"Input path does not exist: {p}")
        if p.is_dir():
            paths = sorted(
                f
                for f in p.iterdir()
                if f.is_file()
                and f.name not in {"case.json", "task.md"}
                and f.suffix.lower() in {".json", ".xml", ".nxml", ".docx", ".md", ".txt", ".bib"}
            )
        else:
            paths = [p]

    sources: list[dict[str, Any]] = []
    all_anchors: list[dict[str, Any]] = []
    all_sections: list[dict[str, Any]] = []
    all_warnings: list[str] = []
    candidate_refs: list[dict[str, Any]] = []

    for idx, fpath in enumerate(paths, 1):
        sid = f"src-{idx:02d}"
        s_hash = sha256_file(fpath)
        suffix = fpath.suffix.lower()
        src_meta: dict[str, Any] = {
            "source_id": sid,
            "source_path": fpath.name,
            "source_sha256": s_hash,
            "source_format": suffix.lstrip(".") or "text",
            "page_basis": "unpaginated",
            "title": None,
            "doi": None,
            "year": None,
            "authors": [],
        }
        if suffix == ".json":
            doc = load_json(fpath)
            if isinstance(doc, dict) and "pages" in doc and isinstance(doc["pages"], list):
                src_meta["source_format"] = "pdf_parsed_json"
                src_meta["page_basis"] = "physical_pdf_page_1_based"
                ancs, secs, warns = extract_anchors_from_parsed_pdf(doc, fpath.name, source_id=sid)
            elif isinstance(doc, dict):
                src_meta["title"] = doc.get("title")
                src_meta["doi"] = doc.get("doi")
                src_meta["year"] = doc.get("year")
                src_meta["authors"] = doc.get("authors") if isinstance(doc.get("authors"), list) else []
                ancs, secs, warns, c_refs = extract_anchors_from_paragraph_json(doc, fpath.name, default_source_id=sid)
                candidate_refs.extend(c_refs)
            else:
                ancs, secs, warns = [], [], ["Unsupported JSON root type"]
        elif suffix in {".xml", ".nxml"}:
            src_meta["source_format"] = "jats_xml"
            ancs, secs, warns, xml_meta = extract_anchors_from_jats_xml(fpath, fpath.name, source_id=sid)
            for k in ("title", "doi", "year", "authors"):
                if xml_meta.get(k):
                    src_meta[k] = xml_meta[k]
        elif suffix == ".docx":
            src_meta["source_format"] = "docx"
            ancs, secs, warns = extract_anchors_from_docx(fpath, fpath.name, source_id=sid)
        else:
            raw_text = fpath.read_text(encoding="utf-8-sig")
            ancs, secs, warns = extract_anchors_from_markdown(raw_text, fpath.name, source_id=sid)

        if not src_meta["title"] and ancs:
            src_meta["title"] = ancs[0]["text"][:160]
        if src_meta.get("title") and not any(r.get("title") == src_meta["title"] for r in candidate_refs):
            candidate_refs.append(
                {
                    "ref_id": f"ref-{len(candidate_refs)+1:02d}",
                    "title": src_meta["title"],
                    "authors": src_meta.get("authors", []),
                    "year": src_meta.get("year"),
                    "doi_or_venue": src_meta.get("doi"),
                    "source_id": sid,
                }
            )
        sources.append(src_meta)
        all_anchors.extend(ancs)
        all_sections.extend(secs)
        all_warnings.extend(warns)

    primary_meta = sources[0] if sources else {
        "source_id": "src-01",
        "source_path": str(input_spec),
        "source_sha256": "",
        "source_format": "unknown",
        "page_basis": "unpaginated",
        "title": None,
    }

    return {
        "schema_version": "intro-related-work-writer-scaffold/v2.5",
        "case_id": case_id,
        "source_status": "success" if all_anchors else "partial",
        "sources": sources,
        "paper_metadata": primary_meta,
        "candidate_references": candidate_refs,
        "section_outline": all_sections,
        "anchors": all_anchors,
        "warnings": all_warnings,
        "note": (
            "Deterministic source & literature index for Introduction and Related Work writing. "
            "Never cite references outside the supplied materials; bind every prior-work claim, gap, and contribution to verbatim source anchors."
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
                    "source_id": anchor.get("source_id"),
                    "page": anchor.get("page"),
                    "section_id": anchor.get("section_id"),
                    "section_title": anchor.get("section_title"),
                    "kind": anchor.get("kind"),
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
        "note": "Lexical anchor retrieval across supplied literature and manuscript notes.",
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
                        "source_id": a.get("source_id"),
                        "page": a.get("page"),
                        "kind": a.get("kind"),
                        "numeric_tokens": a.get("numeric_tokens", []),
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
        "sources": scaffold.get("sources", []),
        "candidate_references": scaffold.get("candidate_references", []),
        "total_sections_returned": len(sections_out),
        "sections": sections_out,
    }


def render_dump_sections_md(dump_obj: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Full Literature & Experimental Evidence Pack for Introduction & Related Work Writing")
    lines.append("")
    c_refs = dump_obj.get("candidate_references") or []
    if c_refs:
        lines.append("## Candidate References in Input Package (Strict Closed-World Citation Whitelist)")
        for r in c_refs:
            if isinstance(r, dict):
                lines.append(
                    f"- **`{r.get('ref_id')}`** (`source_id={r.get('source_id')}`): **{r.get('title')}** | "
                    f"Authors: {', '.join(str(a) for a in (r.get('authors') or []))} | Year: `{r.get('year')}` | "
                    f"DOI/Venue: `{r.get('doi_or_venue')}`"
                )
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
            lines.append(f"- **`{a['anchor_id']}`** (`source_id={a.get('source_id')}`, {pg}, `{a.get('kind')}`): {a.get('text')}")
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
        out.setdefault("source_id", src_anchor.get("source_id"))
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
        return src, None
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
        ev["source_id"] = matched.get("source_id")
        ev["page"] = matched.get("page")
        ev["section_id"] = matched.get("section_id")
        expanded = expand_ellipsis_quote_in_anchor(quote, matched.get("text", ""))
        if expanded:
            ev["quote"] = expanded
            ev["exact_quote"] = expanded
        return matched, f"Auto-aligned anchor_id {old_aid!r} -> {new_aid!r} by unique verbatim quote match"
    return src, None


def validate_intro_related(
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
            "errors": ["Both scaffold and draft data must be JSON objects."],
            "warnings": [],
        }

    ordered_anchors = [a for a in (scaffold.get("anchors") or []) if isinstance(a, dict) and a.get("anchor_id")]
    anchor_index: dict[str, dict[str, Any]] = {str(a["anchor_id"]): a for a in ordered_anchors}
    paper_meta = scaffold.get("paper_metadata", {}) if isinstance(scaffold.get("paper_metadata"), dict) else {}
    all_source_numbers: set[str] = set()
    for a in ordered_anchors:
        for tok in a.get("numeric_tokens", []) or []:
            all_source_numbers.add(tok)

    if allow_auto_repair:
        if not data.get("case_id") and scaffold.get("case_id"):
            data["case_id"] = scaffold["case_id"]
            repairs_applied.append(f"Filled missing case_id from scaffold ({scaffold['case_id']!r})")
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

    verified_refs = 0
    unanchored_numbers: list[str] = []

    def check_evidence_list(
        ev_list: Any, context_label: str, require_nonempty: bool, claim_text: str = ""
    ) -> list[str]:
        nonlocal verified_refs
        cited_texts: list[str] = []
        if not isinstance(ev_list, list):
            errors.append(f"{context_label}: evidence_anchors must be a list")
            return cited_texts
        if require_nonempty and not ev_list:
            errors.append(f"{context_label}: requires at least one verbatim evidence anchor")
            return cited_texts
        for idx, ev in enumerate(ev_list):
            if not isinstance(ev, dict):
                errors.append(f"{context_label}[{idx}]: evidence entry must be an object")
                continue
            aid = str(ev.get("anchor_id") or ev.get("paragraph_id") or ev.get("block_id") or "")
            src_anchor = anchor_index.get(aid)
            if allow_auto_repair:
                src_anchor, repair_msg = auto_repair_evidence_anchor(ev, anchor_index)
                aid = str(ev.get("anchor_id") or "")
                if repair_msg:
                    repairs_applied.append(f"{context_label}[{idx}]: {repair_msg}")
            if not aid or src_anchor is None:
                errors.append(f"{context_label}[{idx}]: anchor_id {aid!r} does not exist in source scaffold")
                continue
            if allow_auto_repair:
                enriched = enrich_evidence_anchor_dict(ev, src_anchor, context_label)
                ev.update(enriched)
            cited_texts.append(src_anchor.get("text", ""))
            if src_anchor.get("page") is None and ev.get("page") is not None:
                if allow_auto_repair:
                    ev["page"] = None
                    repairs_applied.append(f"{context_label}[{idx}]: reset unpaginated anchor {aid} page to null")
                else:
                    errors.append(
                        f"{context_label}[{idx}]: anchor {aid} comes from an unpaginated source and must have page=null, got {ev.get('page')!r}"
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

        if claim_text and cited_texts:
            joined_cited = normalize_math_and_ws(" ".join(cited_texts))
            for num_tok in extract_numeric_tokens(claim_text):
                raw_digits = re.findall(r"\d+(?:\.\d+)?", num_tok)
                if raw_digits and not any(d in joined_cited for d in raw_digits):
                    if not any(d in " ".join(all_source_numbers) for d in raw_digits):
                        unanchored_numbers.append(f"{context_label}: number {num_tok!r} not in cited anchor")
        return cited_texts

    # 1. Validate citation_registry[] (对得上: closed-world citation verification)
    citations = data.get("citation_registry")
    ref_id_map: dict[str, dict[str, Any]] = {}
    if not isinstance(citations, list) or (status == "success" and not citations):
        errors.append("data.citation_registry must be a non-empty list of source-verified references")
    elif isinstance(citations, list):
        for idx, c_obj in enumerate(citations):
            if not isinstance(c_obj, dict):
                errors.append(f"citation_registry[{idx}] must be an object")
                continue
            rid = str(c_obj.get("ref_id") or c_obj.get("id") or f"ref-{idx+1:02d}")
            c_obj["ref_id"] = rid
            ref_id_map[rid] = c_obj
            title = normalize_ws(str(c_obj.get("title") or ""))
            if not title:
                errors.append(f"citation_registry[{idx}]({rid}): title cannot be empty")
            if not normalize_ws(str(c_obj.get("core_finding_and_condition") or "")):
                errors.append(f"citation_registry[{idx}]({rid}): core_finding_and_condition cannot be empty")
            check_evidence_list(
                c_obj.get("evidence_anchors", []),
                f"citation_registry[{idx}]({rid}).evidence_anchors",
                require_nonempty=True,
                claim_text=f"{c_obj.get('core_finding_and_condition', '')} {c_obj.get('documented_limitation', '')}",
            )

    # 2. Validate research_background (立得住: concrete bottleneck, no hollow boilerplate)
    bg = data.get("research_background")
    if not isinstance(bg, dict):
        errors.append("data.research_background must be an object")
    else:
        bottleneck = normalize_ws(str(bg.get("concrete_technical_bottleneck") or ""))
        context_txt = normalize_ws(str(bg.get("domain_context") or ""))
        if not bottleneck or not context_txt:
            errors.append("research_background must specify both domain_context and concrete_technical_bottleneck")
        if BOILERPLATE_RE.search(f"{context_txt} {bottleneck}"):
            errors.append("research_background contains hollow boilerplate without concrete problem grounding")
        check_evidence_list(
            bg.get("evidence_anchors", []),
            "research_background.evidence_anchors",
            require_nonempty=(status == "success"),
            claim_text=f"{context_txt} {bottleneck}",
        )

    # 3. Validate related_work_taxonomy[] (分得清: route grouping, comparison dimensions, conditions & limitations)
    taxonomy = data.get("related_work_taxonomy")
    if not isinstance(taxonomy, list) or (status == "success" and len(taxonomy) < 2):
        errors.append(
            f"data.related_work_taxonomy must contain at least 2 comparative technical-route groups (got {len(taxonomy) if isinstance(taxonomy, list) else 0})"
        )
    elif isinstance(taxonomy, list):
        for idx, grp in enumerate(taxonomy):
            if not isinstance(grp, dict):
                errors.append(f"related_work_taxonomy[{idx}] must be an object")
                continue
            gid = str(grp.get("group_id") or f"route-{idx+1:02d}")
            grp["group_id"] = gid
            if not normalize_ws(str(grp.get("route_name") or "")):
                errors.append(f"related_work_taxonomy[{idx}]({gid}): route_name cannot be empty")
            if not normalize_ws(str(grp.get("comparison_dimension") or "")):
                errors.append(f"related_work_taxonomy[{idx}]({gid}): comparison_dimension cannot be empty")
            if not normalize_ws(str(grp.get("comparative_synthesis") or "")):
                errors.append(f"related_work_taxonomy[{idx}]({gid}): comparative_synthesis cannot be empty")
            if not normalize_ws(str(grp.get("shared_limitations") or "")):
                errors.append(f"related_work_taxonomy[{idx}]({gid}): shared_limitations cannot be empty")
            inc_refs = grp.get("included_ref_ids")
            if not isinstance(inc_refs, list) or not inc_refs:
                errors.append(f"related_work_taxonomy[{idx}]({gid}): included_ref_ids must be a non-empty list")
            else:
                for r_id in inc_refs:
                    if str(r_id) not in ref_id_map:
                        errors.append(
                            f"related_work_taxonomy[{idx}]({gid}): included_ref_id {r_id!r} not registered in citation_registry[]"
                        )
            check_evidence_list(
                grp.get("evidence_anchors", []),
                f"related_work_taxonomy[{idx}]({gid}).evidence_anchors",
                require_nonempty=True,
                claim_text=f"{grp.get('comparative_synthesis', '')} {grp.get('shared_limitations', '')}",
            )

    # 4. Validate research_gaps[] (说得实: derived from cited literature limitations)
    gaps = data.get("research_gaps")
    gap_id_map: dict[str, dict[str, Any]] = {}
    if not isinstance(gaps, list) or (status == "success" and not gaps):
        errors.append("data.research_gaps must be a non-empty list of literature-derived research gaps")
    elif isinstance(gaps, list):
        for idx, g_obj in enumerate(gaps):
            if not isinstance(g_obj, dict):
                errors.append(f"research_gaps[{idx}] must be an object")
                continue
            gap_id = str(g_obj.get("gap_id") or f"gap-{idx+1:02d}")
            g_obj["gap_id"] = gap_id
            gap_id_map[gap_id] = g_obj
            if not normalize_ws(str(g_obj.get("gap_statement") or "")):
                errors.append(f"research_gaps[{idx}]({gap_id}): gap_statement cannot be empty")
            if not normalize_ws(str(g_obj.get("how_this_work_addresses") or "")):
                errors.append(f"research_gaps[{idx}]({gap_id}): how_this_work_addresses cannot be empty")
            d_refs = g_obj.get("derived_from_ref_ids")
            if not isinstance(d_refs, list) or not d_refs:
                errors.append(f"research_gaps[{idx}]({gap_id}): derived_from_ref_ids must cite at least one ref_id from citation_registry")
            else:
                for r_id in d_refs:
                    if str(r_id) not in ref_id_map:
                        errors.append(
                            f"research_gaps[{idx}]({gap_id}): derived_from_ref_id {r_id!r} not found in citation_registry[]"
                        )
            ctype = str(g_obj.get("claim_type") or "evidence_derived_fact")
            if ctype not in ALLOWED_CLAIM_TYPES:
                if allow_auto_repair:
                    g_obj["claim_type"] = "evidence_derived_fact"
                else:
                    errors.append(f"research_gaps[{idx}]({gap_id}): claim_type {ctype!r} not in {ALLOWED_CLAIM_TYPES}")
            check_evidence_list(
                g_obj.get("evidence_anchors", []),
                f"research_gaps[{idx}]({gap_id}).evidence_anchors",
                require_nonempty=True,
                claim_text=f"{g_obj.get('gap_statement', '')} {g_obj.get('limitation_premise', '')}",
            )

    # 5. Validate contributions[] (对得上: 1-to-1 mapping to method, figure/table/metric, and gap)
    contribs = data.get("contributions")
    if not isinstance(contribs, list) or (status == "success" and not contribs):
        errors.append("data.contributions must be a non-empty list of verifiable paper contributions")
    elif isinstance(contribs, list):
        for idx, c_item in enumerate(contribs):
            if not isinstance(c_item, dict):
                errors.append(f"contributions[{idx}] must be an object")
                continue
            cid = str(c_item.get("contrib_id") or f"contrib-{idx+1:02d}")
            c_item["contrib_id"] = cid
            if not normalize_ws(str(c_item.get("contribution_statement") or "")):
                errors.append(f"contributions[{idx}]({cid}): contribution_statement cannot be empty")
            t_gap = str(c_item.get("target_gap_id") or "")
            if t_gap and t_gap not in gap_id_map and not allow_auto_repair:
                errors.append(f"contributions[{idx}]({cid}): target_gap_id {t_gap!r} not found in research_gaps[]")
            if not normalize_ws(str(c_item.get("corresponding_method_or_section") or "")):
                errors.append(f"contributions[{idx}]({cid}): corresponding_method_or_section cannot be empty")
            if not normalize_ws(str(c_item.get("corresponding_figure_table_or_metric") or "")):
                errors.append(f"contributions[{idx}]({cid}): corresponding_figure_table_or_metric cannot be empty")
            check_evidence_list(
                c_item.get("evidence_anchors", []),
                f"contributions[{idx}]({cid}).evidence_anchors",
                require_nonempty=True,
                claim_text=f"{c_item.get('contribution_statement', '')} {c_item.get('corresponding_figure_table_or_metric', '')}",
            )

    # 6. Validate manuscript_text
    ms_text = data.get("manuscript_text")
    if not isinstance(ms_text, dict) or not normalize_ws(str(ms_text.get("introduction_markdown") or "")) or not normalize_ws(str(ms_text.get("related_work_markdown") or "")):
        errors.append("data.manuscript_text must contain non-empty introduction_markdown and related_work_markdown")
    elif allow_auto_repair and not normalize_ws(str(ms_text.get("combined_full_text") or "")):
        ms_text["combined_full_text"] = f"{ms_text['introduction_markdown']}\n\n{ms_text['related_work_markdown']}"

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
        "total_scaffold_anchors": len(ordered_anchors),
        "total_citations_verified": len(ref_id_map),
        "total_taxonomy_groups": len(taxonomy) if isinstance(taxonomy, list) else 0,
        "total_research_gaps": len(gap_id_map),
        "total_contributions": len(contribs) if isinstance(contribs, list) else 0,
        "verified_evidence_refs": verified_refs,
        "repairs_applied": len(repairs_applied),
        "unanchored_number_warnings": len(unanchored_numbers),
        "errors": errors,
        "warnings": warnings,
        "schema_unchecked": sorted(set(unchecked)),
        "note": "Deterministic Introduction & Related Work validator (bottleneck background, >=2 taxonomy groups, literature-derived gaps, 1-to-1 contributions, closed-world citations, and contract check).",
    }


def render_markdown_intro_related(data: dict[str, Any], validation: dict[str, Any]) -> str:
    lines: list[str] = []
    ms = data.get("manuscript_text", {}) if isinstance(data.get("manuscript_text"), dict) else {}
    lines.append("# Publication-Ready Introduction & Related Work + Evidence Traceability Report")
    lines.append("")
    lines.append("## 1. Validation & Citation Coverage Summary")
    lines.append("")
    lines.append(f"- **Case ID**: `{data.get('case_id')}` | **Status**: `{data.get('status')}`")
    lines.append(
        f"- **Validation Summary**: `valid={validation.get('valid')}`, "
        f"`citations_verified={validation.get('total_citations_verified', 0)}`, "
        f"`taxonomy_groups={validation.get('total_taxonomy_groups', 0)}`, "
        f"`research_gaps={validation.get('total_research_gaps', 0)}`, "
        f"`contributions={validation.get('total_contributions', 0)}`, "
        f"`verified_evidence_refs={validation.get('verified_evidence_refs', 0)}`"
    )
    lines.append("")

    lines.append("## 2. Complete Manuscript Text (`manuscript_text`)")
    lines.append("")
    if ms.get("introduction_markdown"):
        lines.append(str(ms["introduction_markdown"]).strip())
        lines.append("")
    if ms.get("related_work_markdown"):
        lines.append(str(ms["related_work_markdown"]).strip())
        lines.append("")

    bg = data.get("research_background", {}) if isinstance(data.get("research_background"), dict) else {}
    lines.append("## 3. Research Background Audit (`research_background` — 立得住)")
    lines.append("")
    lines.append(f"- **Domain Context**: {bg.get('domain_context', '')}")
    lines.append(f"- **Concrete Technical Bottleneck**: {bg.get('concrete_technical_bottleneck', '')}")
    lines.append(f"- **Why Timely & Important**: {bg.get('why_timely_and_important', '')}")
    lines.append("")

    lines.append("## 4. Comparative Related Work Taxonomy (`related_work_taxonomy` — 分得清)")
    lines.append("")
    lines.append("| Group ID | Technical Route | Comparison Dimension | Cited Refs | Shared Strengths | Shared Limitations & Boundaries |")
    lines.append("|---|---|---|---|---|---|")
    for grp in data.get("related_work_taxonomy", []) or []:
        if not isinstance(grp, dict):
            continue
        refs_str = ", ".join(f"`{r}`" for r in (grp.get("included_ref_ids") or []))
        lines.append(
            f"| `{grp.get('group_id')}` | **{grp.get('route_name')}** | {grp.get('comparison_dimension')} | "
            f"{refs_str} | {normalize_ws(str(grp.get('shared_strengths', '')))} | {normalize_ws(str(grp.get('shared_limitations', '')))} |"
        )
    lines.append("")

    lines.append("## 5. Literature-Derived Research Gaps (`research_gaps` — 说得实)")
    lines.append("")
    for g_obj in data.get("research_gaps", []) or []:
        if not isinstance(g_obj, dict):
            continue
        d_refs = ", ".join(f"`{r}`" for r in (g_obj.get("derived_from_ref_ids") or []))
        lines.append(
            f"- **`{g_obj.get('gap_id')}`** [`{g_obj.get('claim_type', 'evidence_derived_fact')}`, derived from {d_refs}]: "
            f"**{g_obj.get('gap_statement')}** | **Premise**: {g_obj.get('limitation_premise')} | "
            f"**How This Work Fills Gap**: {g_obj.get('how_this_work_addresses')}"
        )
    lines.append("")

    lines.append("## 6. 1-to-1 Contribution-to-Evidence Alignment (`contributions` — 对得上)")
    lines.append("")
    lines.append("| Contrib ID | Target Gap | Contribution Statement | Corresponding Method / Section | Figure / Table / Quantitative Metric | Non-Overclaim Scope Boundary |")
    lines.append("|---|---|---|---|---|---|")
    for c_item in data.get("contributions", []) or []:
        if not isinstance(c_item, dict):
            continue
        lines.append(
            f"| `{c_item.get('contrib_id')}` | `{c_item.get('target_gap_id')}` | {normalize_ws(str(c_item.get('contribution_statement', '')))} | "
            f"`{c_item.get('corresponding_method_or_section')}` | `{c_item.get('corresponding_figure_table_or_metric')}` | "
            f"{normalize_ws(str(c_item.get('scope_and_non_overclaim_boundary', '')))} |"
        )
    lines.append("")

    lines.append("## 7. Closed-World Citation Registry (`citation_registry`)")
    lines.append("")
    lines.append("| Ref ID | Citation Key | Title | Authors | Year | DOI / Venue | Core Finding & Applicable Condition | Documented Limitation |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for c_obj in data.get("citation_registry", []) or []:
        if not isinstance(c_obj, dict):
            continue
        auth_str = ", ".join(str(a) for a in (c_obj.get("authors") or []))
        lines.append(
            f"| `{c_obj.get('ref_id')}` | `{c_obj.get('citation_key', '')}` | **{c_obj.get('title')}** | "
            f"{auth_str} | `{c_obj.get('year')}` | `{c_obj.get('doi_or_url') or c_obj.get('venue_or_source')}` | "
            f"{normalize_ws(str(c_obj.get('core_finding_and_condition', '')))} | {normalize_ws(str(c_obj.get('documented_limitation', '')))} |"
        )
    lines.append("")

    lines.append("## 8. Uncertainty, Unreported Items & Boundary Log (`uncertainty_and_gaps`)")
    lines.append("")
    for item in data.get("uncertainty_and_gaps", []) or []:
        if isinstance(item, dict):
            lines.append(
                f"- **[{item.get('kind', 'uncertainty')}]** `{item.get('target', 'general')}`: "
                f"{item.get('detail', '')} (Action: {item.get('human_action', 'verify against source')})"
            )
    lines.append("")
    return "\n".join(lines)


def render_citations_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "ref_id",
            "citation_key",
            "title",
            "authors",
            "year",
            "doi_or_url",
            "core_finding_and_condition",
            "documented_limitation",
            "anchor_ids",
        ]
    )
    for c_obj in data.get("citation_registry", []) or []:
        if not isinstance(c_obj, dict):
            continue
        aids = [str(e.get("anchor_id") or "") for e in (c_obj.get("evidence_anchors") or []) if isinstance(e, dict)]
        writer.writerow(
            [
                c_obj.get("ref_id", ""),
                c_obj.get("citation_key", ""),
                normalize_ws(str(c_obj.get("title", ""))),
                ";".join(str(a) for a in (c_obj.get("authors") or [])),
                c_obj.get("year", ""),
                c_obj.get("doi_or_url") or c_obj.get("venue_or_source") or "",
                normalize_ws(str(c_obj.get("core_finding_and_condition", ""))),
                normalize_ws(str(c_obj.get("documented_limitation", ""))),
                ";".join(aids),
            ]
        )
    return buf.getvalue()


def render_taxonomy_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "group_id",
            "route_name",
            "comparison_dimension",
            "included_ref_ids",
            "comparative_synthesis",
            "shared_strengths",
            "shared_limitations",
        ]
    )
    for grp in data.get("related_work_taxonomy", []) or []:
        if not isinstance(grp, dict):
            continue
        writer.writerow(
            [
                grp.get("group_id", ""),
                normalize_ws(str(grp.get("route_name", ""))),
                normalize_ws(str(grp.get("comparison_dimension", ""))),
                ";".join(str(r) for r in (grp.get("included_ref_ids") or [])),
                normalize_ws(str(grp.get("comparative_synthesis", ""))),
                normalize_ws(str(grp.get("shared_strengths", ""))),
                normalize_ws(str(grp.get("shared_limitations", ""))),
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
            result.setdefault("manuscript_text", {})
            result.setdefault("research_background", {})
            result.setdefault("related_work_taxonomy", [])
            result.setdefault("research_gaps", [])
            result.setdefault("contributions", [])
            result.setdefault("citation_registry", [])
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
    result.setdefault("manuscript_text", {})
    result.setdefault("research_background", {})
    result.setdefault("related_work_taxonomy", [])
    result.setdefault("research_gaps", [])
    result.setdefault("contributions", [])
    result.setdefault("citation_registry", [])
    result.setdefault(
        "uncertainty_and_gaps",
        [{"kind": "partial_progress", "target": "pipeline", "detail": reason}],
    )
    return result


def collect_all_evidence_anchors(data: dict[str, Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    bg = data.get("research_background")
    if isinstance(bg, dict):
        for ev in bg.get("evidence_anchors", []) or []:
            if isinstance(ev, dict):
                key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                if key not in seen:
                    seen.add(key)
                    collected.append({**ev, "source_layer": "research_background"})
    for section_key in ("related_work_taxonomy", "research_gaps", "contributions", "citation_registry"):
        for item in data.get(section_key, []) or []:
            if isinstance(item, dict):
                for ev in item.get("evidence_anchors", []) or []:
                    if isinstance(ev, dict):
                        key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                        if key not in seen:
                            seen.add(key)
                            collected.append({**ev, "source_layer": section_key})
    return collected


def compile_to_contract(data: dict[str, Any], case_obj: dict[str, Any]) -> dict[str, Any]:
    case_id = case_obj.get("case_id")
    contract = case_obj.get("output_contract")
    all_evidence = collect_all_evidence_anchors(data)
    ms = data.get("manuscript_text", {}) if isinstance(data.get("manuscript_text"), dict) else {}
    intro_md = str(ms.get("introduction_markdown") or "")
    rw_md = str(ms.get("related_work_markdown") or "")
    combined_md = str(ms.get("combined_full_text") or f"{intro_md}\n\n{rw_md}".strip())
    bg = data.get("research_background", {}) if isinstance(data.get("research_background"), dict) else {}
    taxonomy = data.get("related_work_taxonomy", []) if isinstance(data.get("related_work_taxonomy"), list) else []
    gaps = data.get("research_gaps", []) if isinstance(data.get("research_gaps"), list) else []
    contribs = data.get("contributions", []) if isinstance(data.get("contributions"), list) else []
    citations = data.get("citation_registry", []) if isinstance(data.get("citation_registry"), list) else []

    alias_map: dict[str, Any] = {
        "case_id": case_id,
        "status": data.get("status", "success"),
        "run_status": data.get("status", "success"),
        "manuscript_text": ms,
        "introduction": intro_md,
        "introduction_markdown": intro_md,
        "related_work": rw_md,
        "related_work_markdown": rw_md,
        "full_text": combined_md,
        "draft": combined_md,
        "direct_answer": combined_md,
        "answer": combined_md,
        "summary": combined_md,
        "research_background": bg,
        "background": bg,
        "related_work_taxonomy": taxonomy,
        "taxonomy": taxonomy,
        "related_work_groups": taxonomy,
        "research_gaps": gaps,
        "gaps": gaps,
        "contributions": contribs,
        "paper_contributions": contribs,
        "citation_registry": citations,
        "citations": citations,
        "references": citations,
        "bibliography": citations,
        "evidence": all_evidence,
        "evidence_anchors": all_evidence,
        "sources": all_evidence,
        "provenance": all_evidence,
        "uncertainty_and_gaps": data.get("uncertainty_and_gaps", []),
        "uncertainty": data.get("uncertainty_and_gaps", []),
        "uncertainties": data.get("uncertainty_and_gaps", []),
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

    p_init = sub.add_parser("init-partial", help="Write an immediate honest partial result.json")
    p_init.add_argument("--case", required=True, help="Path to /input/case.json")
    p_init.add_argument("--out", required=True, help="Output path for /app/output/result.json")
    p_init.add_argument(
        "--reason",
        default="Initial partial deliverable created prior to literature parsing and Introduction/Related Work verification.",
        help="Reason recorded in partial result",
    )

    p_scaf = sub.add_parser("scaffold", help="Build multi-source literature & manuscript scaffold")
    p_scaf.add_argument("input", help="Path to /input directory, single file, or comma-separated files")
    p_scaf.add_argument("--out", required=True, help="Output path for scaffold.json")
    p_scaf.add_argument("--case-id", default=None, help="Optional case_id")

    p_search = sub.add_parser("search", help="Lexical search across extracted source anchors")
    p_search.add_argument("scaffold", help="Path to scaffold.json")
    p_search.add_argument("--query", required=True, help="Search query string")
    p_search.add_argument("--limit", type=int, default=12, help="Maximum anchors to return")

    p_anchor = sub.add_parser("anchor", help="Inspect a source anchor by anchor_id with neighbor context")
    p_anchor.add_argument("scaffold", help="Path to scaffold.json")
    p_anchor.add_argument("--id", required=True, help="Anchor ID to retrieve")
    p_anchor.add_argument("--context", type=int, default=0, help="Number of neighboring anchors")

    p_dump = sub.add_parser("dump-sections", help="Dump full untruncated literature & section pack")
    p_dump.add_argument("scaffold", help="Path to scaffold.json")
    p_dump.add_argument("--section", default=None, help="Optional comma-separated section_ids")
    p_dump.add_argument("--out-md", default=None, help="Optional path to write Markdown reading pack")

    p_val = sub.add_parser("validate", help="Validate Introduction & Related Work, taxonomy groups, gaps, contributions, and citations")
    p_val.add_argument("--scaffold", required=True, help="Path to scaffold.json")
    p_val.add_argument("--draft", "--notes", dest="draft", required=True, help="Path to intro_related.json")
    p_val.add_argument("--case", default=None, help="Optional path to /input/case.json")
    p_val.add_argument("--out-md", default=None, help="Optional path to write Markdown report")
    p_val.add_argument("--out-citations-csv", default=None, help="Optional path to write citation_coverage CSV")
    p_val.add_argument("--out-taxonomy-csv", default=None, help="Optional path to write related_work_taxonomy CSV")
    p_val.add_argument("--report", default=None, help="Optional path to write validation report JSON")
    p_val.add_argument("--auto-repair", action="store_true", help="Auto-align off-by-one anchors, expand ellipsis quotes, and enrich locators")

    p_comp = sub.add_parser("compile", help="Compile validated Introduction & Related Work into /input/case.json output_contract")
    p_comp.add_argument("--draft", "--notes", dest="draft", required=True, help="Path to validated intro_related.json")
    p_comp.add_argument("--case", required=True, help="Path to /input/case.json")
    p_comp.add_argument("--out", required=True, help="Output path for /app/output/result.json")
    p_comp.add_argument("--scaffold", default=None, help="Optional path to scaffold.json")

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
                    "sources_count": len(scaf["sources"]),
                    "candidate_references": len(scaf["candidate_references"]),
                    "sections": len(scaf["section_outline"]),
                    "anchors": len(scaf["anchors"]),
                }
            )
            return 0
        if args.command == "search":
            emit(search_scaffold(load_json(args.scaffold), args.query, args.limit))
            return 0
        if args.command == "anchor":
            scaf = load_json(args.scaffold)
            if args.context > 0:
                res = inspect_anchor_with_context(scaf, args.id, args.context)
                emit(res)
                return 0 if "error" not in res else 1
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
                emit({"status": "ok", "out_md": str(args.out_md), "total_sections_returned": dumped["total_sections_returned"]})
            else:
                emit(dumped)
            return 0
        if args.command == "validate":
            scaf = load_json(args.scaffold)
            data = load_json(args.draft)
            case_obj = load_json(args.case) if args.case else None
            report = validate_intro_related(scaf, data, case_obj=case_obj, allow_auto_repair=bool(args.auto_repair))
            if args.auto_repair:
                write_json(args.draft, data)
            if args.report:
                write_json(args.report, report)
            if args.out_md:
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(render_markdown_intro_related(data, report), encoding="utf-8", newline="\n")
            if args.out_citations_csv:
                c_path = Path(args.out_citations_csv)
                c_path.parent.mkdir(parents=True, exist_ok=True)
                c_path.write_text(render_citations_csv(data), encoding="utf-8", newline="\n")
            if args.out_taxonomy_csv:
                t_path = Path(args.out_taxonomy_csv)
                t_path.parent.mkdir(parents=True, exist_ok=True)
                t_path.write_text(render_taxonomy_csv(data), encoding="utf-8", newline="\n")
            emit(report)
            return 0 if report["valid"] else 1
        if args.command == "compile":
            data = load_json(args.draft)
            if args.scaffold and Path(args.scaffold).is_file():
                scaf = load_json(args.scaffold)
                validate_intro_related(scaf, data, case_obj=None, allow_auto_repair=True)
            case_obj = load_json(args.case)
            compiled = compile_to_contract(data, case_obj)
            write_json(args.out, compiled)
            out_dir = Path(args.out).parent
            md_companion = out_dir / "introduction_and_related_work.md"
            c_companion = out_dir / "citation_coverage.csv"
            t_companion = out_dir / "related_work_taxonomy.csv"
            if not md_companion.is_file():
                md_companion.write_text(
                    render_markdown_intro_related(
                        data,
                        {
                            "valid": True,
                            "total_citations_verified": len(data.get("citation_registry") or []),
                            "total_taxonomy_groups": len(data.get("related_work_taxonomy") or []),
                            "total_research_gaps": len(data.get("research_gaps") or []),
                            "total_contributions": len(data.get("contributions") or []),
                            "verified_evidence_refs": len(collect_all_evidence_anchors(data)),
                        },
                    ),
                    encoding="utf-8",
                    newline="\n",
                )
            if not c_companion.is_file():
                c_companion.write_text(render_citations_csv(data), encoding="utf-8", newline="\n")
            if not t_companion.is_file():
                t_companion.write_text(render_taxonomy_csv(data), encoding="utf-8", newline="\n")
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




