#!/usr/bin/env python3
"""Deterministic, source-grounded literature index (standard library only).

No authoring decisions are made here: file sources start as ``unclassified``.
Metadata anchors are explicitly ineligible for scientific claims. All evidence IDs
are namespaced by a stable file identity, including references inside containers.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

__all__ = ["build_scaffold", "dump_sections_for_reading", "render_dump_sections_md",
           "search_scaffold", "inspect_anchor_with_context", "normalize_ws"]
PDF_PACKAGE_BUDGET_SECONDS = 180.0
_SUFFIXES = {".json", ".xml", ".nxml", ".docx", ".md", ".markdown", ".txt", ".tex", ".bib", ".ris", ".pdf"}
_SKIP_DIRS = {"environment", "env", "venv", ".venv", "node_modules", "__pycache__", ".git",
              "output", "outputs", "out", "results", "artifacts", "输出", "输出文件", "运行结果"}
_SKIP_FILES = {"case.json", "task.md", "contract_result.json", "contract_review.json"}
_COLLECTIONS = ("references", "literature", "papers", "citations")
_BODY_KEYS = ("paragraphs", "segments", "blocks", "items", "sections", "content", "body", "full_text", "text")
_META_ALIASES = {"title": ("title", "article_title", "article-title"),
                 "authors": ("authors", "author"), "year": ("year", "publication_year"),
                 "doi": ("doi", "DOI"), "venue": ("venue", "journal", "booktitle", "container-title"),
                 "url": ("url", "URL")}
_NUMERIC = re.compile(r"(?<![\w])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*%|\s*±\s*\d+(?:\.\d+)?)?")
_HEADING = re.compile(r"^(?:abstract|introduction|background|related work|methods?|materials? and methods?|results?|discussion|conclusions?|references|appendix|摘要|引言|相关工作|方法|结果|讨论|结论|参考文献)(?:\b|\s|$)", re.I)


def normalize_ws(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text if text is not None else "").replace("\xa0", " ")).strip()


def _json_load(path: Path) -> Any:
    def reject(value: str) -> None:
        raise ValueError("Non-finite JSON constant: " + value)
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=reject)


def _sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stable_id(path: str) -> str:
    return "src-" + hashlib.sha256(path.replace("\\", "/").encode("utf-8")).hexdigest()[:20]


def _pointer(base: str, key: Any) -> str:
    return base + "/" + str(key).replace("~", "~0").replace("/", "~1")


def _scalar(value: Any) -> str:
    return normalize_ws(value) if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


class _Index:
    def __init__(self, case_id: str | None):
        self.data = {"schema_version": "source-index/v1", "case_id": case_id,
                     "sources": [], "candidate_references": [], "section_outline": [],
                     "anchors": [], "tables": [], "warnings": [], "warning_details": []}
        self.sections: dict[tuple[str, str], dict[str, Any]] = {}
        self.ids: set[str] = set()
        self.pdf_seconds_used = 0.0

    def warn(self, code: str, message: str, source: dict | None = None) -> None:
        detail = {"code": code, "message": message}
        if source:
            detail.update(source_id=source["source_id"], source_path=source["source_path"])
            source.setdefault("warnings", []).append(f"{code}: {message}")
        self.data["warning_details"].append(detail)
        self.data["warnings"].append(f"{code}: " + (f"[{source['source_path']}] " if source else "") + message)

    def source(self, path: str, fmt: str, *, sid: str | None = None,
               parent: dict | None = None, role: Any = None, raw_path: str | None = None) -> dict:
        sid = sid or _stable_id(path)
        record = {"source_id": sid, "source_path": path, "source_format": fmt,
                  "source_sha256": None, "page_basis": "unpaginated",
                  "source_role": role if isinstance(role, str) and role else "unclassified",
                  "content_level": "metadata_only", "availability": "metadata_only",
                  "metadata_only": True, "status": "success", "title": None,
                  "authors": [], "year": None, "doi": None, "doi_or_url": None, "url": None, "venue": None,
                  "anchor_ids": [], "metadata_evidence": [], "tables": [], "warnings": []}
        if parent:
            record["parent_source_id"] = parent["source_id"]
            record["source_sha256"] = parent.get("source_sha256")
        if raw_path is not None:
            record["original_source_path"] = raw_path
        self.data["sources"].append(record)
        return record

    def level(self, source: dict, level: str) -> None:
        ranks = {"metadata_only": 0, "abstract_only": 1, "full_text": 2}
        if ranks[level] >= ranks[source["content_level"]]:
            source.update(content_level=level, availability=level, metadata_only=level == "metadata_only")

    def anchor(self, source: dict, original_id: Any, text: Any, *, section: str = "Main Text",
               kind: str = "paragraph", page: Any = None, bbox: Any = None,
               method: str = "structured_json", path: str | None = None,
               extra: dict | None = None, evidence: bool = True) -> dict | None:
        if not isinstance(text, str) or not text.strip():
            return None
        original_id = str(original_id or f"p{len(source['anchor_ids']) + 1:04d}")
        base = source["source_id"] + ":" + original_id
        aid, count = base, 1
        while aid in self.ids:
            count += 1
            aid = base + f":occ-{count}"
        self.ids.add(aid)
        sec_key = (source["source_id"], section)
        if sec_key not in self.sections:
            n = 1 + sum(1 for key in self.sections if key[0] == source["source_id"])
            entry = {"section_id": f"{source['source_id']}:sec-{n:03d}",
                     "source_id": source["source_id"], "source_path": source["source_path"],
                     "title": section, "page_start": None, "page_end": None,
                     "anchor_ids": [], "anchor_count": 0}
            self.sections[sec_key] = entry
            self.data["section_outline"].append(entry)
        sec = self.sections[sec_key]
        anchor = {"anchor_id": aid, "paragraph_id": aid, "original_anchor_id": original_id,
                  "source_id": source["source_id"], "source_path": source["source_path"],
                  "page": page, "physical_page": page if source["page_basis"] == "physical_pdf_page_1_based" else None,
                  "page_basis": source["page_basis"], "bbox": copy.deepcopy(bbox),
                  "reading_order": len(source["anchor_ids"]),
                  "section_id": sec["section_id"], "section_title": section, "kind": kind,
                  "extraction_method": method, "numeric_tokens": _NUMERIC.findall(normalize_ws(text)),
                  "text": normalize_ws(text), "raw_text": text, "scientific_evidence": evidence}
        if path is not None:
            anchor["value_path"] = path
        if extra:
            anchor.update(extra)
        self.data["anchors"].append(anchor)
        source["anchor_ids"].append(aid)
        sec["anchor_ids"].append(aid)
        sec["anchor_count"] += 1
        if isinstance(page, int) and not isinstance(page, bool):
            sec["page_start"] = min(page, sec["page_start"]) if sec["page_start"] is not None else page
            sec["page_end"] = max(page, sec["page_end"]) if sec["page_end"] is not None else page
        return anchor

    def metadata(self, source: dict, field: str, value: Any, path: str, *,
                 raw_text: str | None = None, method: str = "structured_metadata") -> None:
        if value is None or value == "" or value == []:
            return
        source[field] = copy.deepcopy(value)
        shown = raw_text if raw_text is not None else json.dumps(value, ensure_ascii=False)
        anchor = self.anchor(source, f"meta-{len(source['metadata_evidence']) + 1:04d}", shown,
                             section="Bibliographic Metadata", kind="metadata", evidence=False,
                             method=method, path=path)
        source["metadata_evidence"].append({"field": field, "value": copy.deepcopy(value),
                                            "value_path": path, "source_id": source["source_id"],
                                            "source_path": source["source_path"], "raw_text": shown,
                                            "anchor_ids": [anchor["anchor_id"]] if anchor else []})

    def reference(self, source: dict, original_ref_id: Any = None) -> dict:
        rid = source["source_id"] + ":ref"
        ref = {"ref_id": rid, "original_ref_id": original_ref_id, "source_id": source["source_id"],
               "source_path": source["source_path"], "title": source.get("title"),
               "authors": copy.deepcopy(source.get("authors", [])), "year": source.get("year"),
               "doi": source.get("doi"), "doi_or_url": source.get("doi") or source.get("url"),
               "url": source.get("url"), "venue": source.get("venue"),
               "content_level": source["content_level"], "metadata_only": source["metadata_only"],
               "anchor_ids": list(source["anchor_ids"]),
               "metadata_evidence": copy.deepcopy(source["metadata_evidence"])}
        self.data["candidate_references"].append(ref)
        return ref


def _json_metadata(index: _Index, source: dict, obj: dict, path: str) -> None:
    for field, aliases in _META_ALIASES.items():
        for alias in aliases:
            if obj.get(alias) is not None and obj[alias] != "":
                index.metadata(source, field, obj[alias], _pointer(path, alias))
                break
    role = obj.get("source_role", obj.get("role"))
    if isinstance(role, str) and role:
        source["source_role"] = role


def _bibliographic(obj: dict, explicit: bool = False) -> bool:
    if any(key in obj for key in ("manifest_version", "instructions", "instruction", "task", "prompt", "task_prompt")):
        return False
    if explicit:
        return any(obj.get(key) for aliases in _META_ALIASES.values() for key in aliases)
    title = any(obj.get(key) for key in _META_ALIASES["title"])
    identity = any(obj.get(key) for key in ("authors", "author", "doi", "DOI", "year", "publication_year", "journal", "venue"))
    return bool(title and identity)


def _reference_source(index: _Index, parent: dict, key: str, fmt: str, role: Any = None) -> dict:
    # The structural path is stable even when two records supply the same ref_id.
    token = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return index.source(parent["source_path"], fmt, sid=parent["source_id"] + ":ref-" + token,
                        parent=parent, role=role)


def _json_reference(index: _Index, parent: dict, item: Any, path: str) -> None:
    if isinstance(item, str):
        if not item.strip():
            return
        source = _reference_source(index, parent, path, "reference_string")
        index.metadata(source, "citation_text", item, path)
        index.reference(source)
        return
    if not isinstance(item, dict) or not _bibliographic(item, explicit=True):
        index.warn("missing_material", "Reference entry has no supplied bibliographic metadata: " + path, parent)
        return
    source = _reference_source(index, parent, path, "reference_json", item.get("source_role", item.get("role")))
    source["value_path"] = path
    _json_metadata(index, source, item, path)
    _json_body(index, source, item, path)
    index.reference(source, item.get("ref_id", item.get("id")))


def _add_tables(index: _Index, source: dict, tables: Any, path: str = "/tables") -> None:
    if not isinstance(tables, list):
        return
    for number, item in enumerate(tables):
        if not isinstance(item, dict):
            continue
        original = str(item.get("id") or item.get("table_id") or f"table-{number + 1:04d}")
        table = copy.deepcopy(item)
        table.update(table_id=source["source_id"] + ":" + original,
                     original_table_id=original, source_id=source["source_id"],
                     source_path=source["source_path"], value_path=_pointer(path, number))
        source["tables"].append(table)
        index.data["tables"].append(table)


def _json_body(index: _Index, source: dict, obj: Any, path: str, section: str = "Main Text",
               abstract: bool = False) -> None:
    if isinstance(obj, str):
        anchor = index.anchor(source, f"json-{len(source['anchor_ids']) + 1:04d}", obj,
                              section=section, kind="abstract" if abstract else "paragraph", path=path)
        if anchor:
            index.level(source, "abstract_only" if abstract else "full_text")
        return
    if isinstance(obj, list):
        for number, item in enumerate(obj):
            _json_body(index, source, item, _pointer(path, number), section, abstract)
        return
    if not isinstance(obj, dict):
        return
    for key in _COLLECTIONS:
        refs = obj.get(key)
        if isinstance(refs, list):
            for number, item in enumerate(refs):
                _json_reference(index, source, item, _pointer(_pointer(path, key), number))
        elif isinstance(refs, dict):
            for name, item in refs.items():
                _json_reference(index, source, item, _pointer(_pointer(path, key), name))
    if isinstance(obj.get("tables"), list):
        _add_tables(index, source, obj["tables"], _pointer(path, "tables"))
    sec_value = obj.get("section_title", obj.get("section", obj.get("heading")))
    if isinstance(sec_value, str) and sec_value:
        section = normalize_ws(sec_value)
    elif isinstance(obj.get("title"), str) and any(key in obj for key in ("paragraphs", "sections", "content")):
        section = normalize_ws(obj["title"])
    if isinstance(obj.get("abstract"), (str, list, dict)):
        _json_body(index, source, obj["abstract"], _pointer(path, "abstract"), "Abstract", True)
    elif isinstance(obj.get("summary"), str):
        _json_body(index, source, obj["summary"], _pointer(path, "summary"), "Supplied Summary", True)
    text_key = next((key for key in ("text", "content", "full_text", "body") if isinstance(obj.get(key), str)), None)
    if text_key is None and isinstance(obj.get("source"), str) and any(key in obj for key in ("paragraph_id", "block_id", "anchor_id")):
        text_key = "source"
    if text_key is not None:
        kind = str(obj.get("kind", "abstract" if abstract else "paragraph"))
        is_meta = kind in {"metadata", "heading", "title", "section_header"}
        if obj.get("page") is not None and source["page_basis"] == "unpaginated":
            source["page_basis"] = "provided_page_number"
        original = obj.get("anchor_id") or obj.get("paragraph_id") or obj.get("block_id") or obj.get("id")
        extra = {key: copy.deepcopy(obj[key]) for key in ("reading_order", "source_id") if key in obj}
        if "source_id" in extra:
            extra["original_source_id"] = extra.pop("source_id")
        anchor = index.anchor(source, original, obj[text_key], section=section, kind=kind,
                              page=obj.get("page"), bbox=obj.get("bbox"), path=_pointer(path, text_key),
                              evidence=not is_meta, extra=extra)
        if anchor and not is_meta:
            index.level(source, "abstract_only" if abstract or kind == "abstract" else "full_text")
    for key in _BODY_KEYS:
        value = obj.get(key)
        if key in _COLLECTIONS or key == text_key or not isinstance(value, (list, dict)):
            continue
        value_path = _pointer(path, key)
        if key == "sections" and isinstance(value, dict):
            for heading, content in value.items():
                _json_body(index, source, content, _pointer(value_path, heading), str(heading), abstract)
        else:
            _json_body(index, source, value, value_path, section, abstract)


def _parse_json(index: _Index, source: dict, doc: Any) -> None:
    if isinstance(doc, dict) and isinstance(doc.get("pages"), list):
        _parsed_pdf(index, source, doc)
        return
    if isinstance(doc, list):
        for number, item in enumerate(doc):
            path = _pointer("", number)
            if isinstance(item, dict) and (_bibliographic(item) or (item.get("title") and item.get("abstract"))):
                _json_reference(index, source, item, path)
            else:
                _json_body(index, source, item, path)
    elif isinstance(doc, dict):
        if doc.get("page_basis"):
            source["page_basis"] = str(doc["page_basis"])
        role = doc.get("source_role", doc.get("role"))
        if isinstance(role, str) and role:
            source["source_role"] = role
        manifest = any(key in doc for key in ("manifest_version", "files", "input_files", "materials", "instructions", "task_prompt"))
        if not manifest:
            _json_metadata(index, source, doc, "")
        _json_body(index, source, doc, "")
        if not manifest and _bibliographic(doc):
            index.reference(source, doc.get("ref_id", doc.get("id")))
    else:
        index.warn("unreadable", "Unsupported JSON root; expected object or list.", source)


def _markdown(index: _Index, source: dict, text: str, method: str = "markdown_text") -> None:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.splitlines()
    section, pending, start, counter, fence = "Opening / Front Matter", [], 1, 0, None

    def flush() -> None:
        nonlocal pending, counter
        raw = "\n".join(pending).strip()
        pending = []
        if raw:
            counter += 1
            anchor = index.anchor(source, f"p{counter:04d}", raw, section=section,
                                  method=method, path=f"line:{start}",
                                  kind="abstract" if _HEADING.match(section) and section.casefold().startswith(("abstract", "摘要")) else "paragraph")
            if anchor:
                index.level(source, "abstract_only" if section.casefold().startswith(("abstract", "摘要")) else "full_text")

    n = 0
    while n < len(lines):
        line = lines[n]
        if line.lstrip().startswith(("```", "~~~")):
            marker = line.lstrip()[:3]
            fence = None if fence == marker else marker if fence is None else fence
        heading = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line) if fence is None else None
        latex = re.match(r"\s*\\(section|subsection|subsubsection|chapter)\*?\{(.+)\}\s*$", line) if fence is None else None
        setext = n + 1 < len(lines) and bool(re.fullmatch(r"\s*(?:={3,}|-{3,})\s*", lines[n + 1])) and bool(line.strip()) and fence is None
        plain = fence is None and len(line.strip()) <= 140 and bool(_HEADING.match(line.strip())) and (n == 0 or not lines[n - 1].strip()) and (n + 1 == len(lines) or not lines[n + 1].strip())
        if heading or latex or setext or plain:
            flush()
            section = normalize_ws(heading.group(2) if heading else latex.group(2) if latex else line)
            counter += 1
            index.anchor(source, f"p{counter:04d}", section, section=section, kind="heading",
                         method=method, path=f"line:{n + 1}", evidence=False)
            if setext:
                n += 1
        elif not line.strip() and fence is None:
            flush()
        else:
            if not pending:
                start = n + 1
            pending.append(line)
        n += 1
    flush()


def _docx(index: _Index, source: dict, path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = []
    for element in root.iter():
        if _local(element.tag) == "p":
            text = "".join(item.text or "" for item in element.iter() if _local(item.tag) == "t")
            if text.strip():
                paragraphs.append(text)
    _markdown(index, source, "\n\n".join(paragraphs), "docx_xml")


def _jats(index: _Index, source: dict, path: Path) -> None:
    root = ET.parse(path).getroot()
    seen = set()

    def children_named(element: ET.Element, name: str) -> list[ET.Element]:
        return [child for child in element.iter() if _local(child.tag) == name]

    def value(element: ET.Element) -> str:
        return normalize_ws(" ".join(x.strip() for x in element.itertext() if x and x.strip()))

    for field, tag in (("title", "article-title"), ("doi", "article-id"),
                       ("year", "year"), ("authors", "contrib"), ("venue", "journal-title")):
        for elem in children_named(root, tag):
            if field == "doi" and elem.attrib.get("pub-id-type") != "doi":
                continue
            if field == "authors" and elem.attrib.get("contrib-type", "author") != "author":
                continue
            raw = value(elem)
            if not raw:
                continue
            if field == "authors":
                surname = next((value(x) for x in elem.iter() if _local(x.tag) == "surname"), "")
                given = next((value(x) for x in elem.iter() if _local(x.tag) == "given-names"), "")
                raw = normalize_ws(given + " " + surname) or raw
                existing = source.get("authors", [])
                if raw in existing:
                    continue
                # Preserve each author's JATS structure separately, while offering a list for registry matching.
                source["authors"] = existing + [raw]
                index.metadata(source, "authors", source["authors"], f"xml:{elem.attrib.get('id', 'contrib')}", raw_text=raw, method="jats_xml_metadata")
                continue
            if field == "year":
                if not re.fullmatch(r"\d{4}", raw):
                    continue
                raw = int(raw)
            if field == "doi":
                key = "article-id[pub-id-type=doi]"
            else:
                key = tag
            if field not in seen:
                index.metadata(source, field, raw, f"xml:{key}", raw_text=value(elem), method="jats_xml_metadata")
                seen.add(field)
    for elem in children_named(root, "abstract"):
        raw = value(elem)
        if raw:
            index.anchor(source, elem.attrib.get("id") or f"abstract-{len(source['anchor_ids']) + 1:04d}", raw,
                         section="Abstract", kind="abstract", method="jats_xml", path=f"xml:abstract#{elem.attrib.get('id', '')}")
            index.level(source, "abstract_only")
    for sec in children_named(root, "sec"):
        title_elem = next((child for child in sec if _local(child.tag) == "title"), None)
        section = value(title_elem) if title_elem is not None else "Section"
        for para in (child for child in sec.iter() if _local(child.tag) == "p"):
            raw = value(para)
            if raw:
                index.anchor(source, para.attrib.get("id") or f"p{len(source['anchor_ids']) + 1:04d}", raw,
                             section=section, method="jats_xml", path=f"xml:p#{para.attrib.get('id', '')}")
                index.level(source, "full_text")
    if not any(a["source_id"] == source["source_id"] and a["scientific_evidence"] for a in index.data["anchors"]):
        for para in children_named(root, "p"):
            raw = value(para)
            if raw:
                index.anchor(source, para.attrib.get("id") or f"p{len(source['anchor_ids']) + 1:04d}", raw,
                             section="Main Text", method="jats_xml", path=f"xml:p#{para.attrib.get('id', '')}")
                index.level(source, "full_text")
    refs = []
    for container in children_named(root, "ref-list"):
        refs.extend(child for child in container if _local(child.tag) == "ref")
    for number, elem in enumerate(refs, 1):
        rid = elem.attrib.get("id") or f"ref-{number:04d}"
        ref_source = _reference_source(index, source, f"jats:{rid}:{number}", "jats_reference")
        ref_source["value_path"] = f"xml:ref#{rid}"
        raw_citation = value(elem)
        if raw_citation:
            index.metadata(ref_source, "citation_text", raw_citation, f"xml:ref#{rid}", method="jats_xml_metadata")
        for field, tag in (("title", "article-title"), ("year", "year"), ("doi", "pub-id"), ("venue", "source")):
            target = next((x for x in elem.iter() if _local(x.tag) == tag), None)
            if target is None:
                continue
            if field == "doi" and target.attrib.get("pub-id-type") != "doi":
                continue
            raw = value(target)
            if not raw:
                continue
            if field == "year" and re.fullmatch(r"\d{4}", raw):
                raw = int(raw)
            index.metadata(ref_source, field, raw, f"xml:ref#{rid}/{tag}", raw_text=value(target), method="jats_xml_metadata")
        authors = []
        for contrib in (x for x in elem.iter() if _local(x.tag) == "name"):
            given = next((value(x) for x in contrib.iter() if _local(x.tag) == "given-names"), "")
            surname = next((value(x) for x in contrib.iter() if _local(x.tag) == "surname"), "")
            author = normalize_ws(given + " " + surname)
            if author:
                authors.append(author)
        if authors:
            index.metadata(ref_source, "authors", authors, f"xml:ref#{rid}/person-group/name", raw_text="; ".join(authors), method="jats_xml_metadata")
        index.reference(ref_source, rid)


def _parse_bibtex_entries(text: str) -> list[dict[str, str]]:
    entries = []
    pos = 0
    while True:
        match = re.search(r"@\s*([\w-]+)\s*[({]", text[pos:])
        if not match:
            break
        start = pos + match.end()
        opener = text[pos + match.start():pos + match.end()].rstrip()[-1]
        closer = "}" if opener == "{" else ")"
        depth, quote, escaped, end = 1, False, False, start
        while end < len(text) and depth:
            char = text[end]
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quote = not quote
            elif not quote and char == opener:
                depth += 1
            elif not quote and char == closer:
                depth -= 1
            end += 1
        if depth:
            pos = start
            continue
        body = text[start:end - 1]
        comma = body.find(",")
        key = body[:comma].strip() if comma >= 0 else ""
        fields_text = body[comma + 1:] if comma >= 0 else ""
        fields = {}
        for field_match in re.finditer(r"(?:^|,)\s*([\w-]+)\s*=\s*", fields_text):
            name = field_match.group(1).casefold()
            value_start = field_match.end()
            while value_start < len(fields_text) and fields_text[value_start].isspace():
                value_start += 1
            if value_start < len(fields_text) and fields_text[value_start] in "{\"":
                quote_char = fields_text[value_start]
                close_char = "}" if quote_char == "{" else '"'
                level, cursor, escaped2 = 1, value_start + 1, False
                while cursor < len(fields_text) and level:
                    c = fields_text[cursor]
                    if escaped2:
                        escaped2 = False
                    elif c == "\\":
                        escaped2 = True
                    elif quote_char == "{" and c == "{":
                        level += 1
                    elif c == close_char:
                        level -= 1
                    cursor += 1
                value = fields_text[value_start + 1:max(value_start + 1, cursor - 1)]
            else:
                delim = fields_text.find(",", value_start)
                cursor = len(fields_text) if delim < 0 else delim
                value = fields_text[value_start:cursor]
            fields[name] = normalize_ws(re.sub(r"\\([%&_$#{}])", r"\1", re.sub(r"[{}]", "", value)))
        entries.append({"entry_type": match.group(1), "key": key, **fields})
        pos = end
    return entries


def _bibtex(index: _Index, parent: dict, text: str) -> None:
    entries = _parse_bibtex_entries(text)
    if not entries:
        index.warn("unreadable", "No BibTeX entries could be parsed.", parent)
    for number, entry in enumerate(entries, 1):
        title = entry.get("title", "")
        author_text = entry.get("author", "")
        if not title and not author_text and not entry.get("doi"):
            continue
        ref = _reference_source(index, parent, f"bibtex:{entry.get('key') or number}", "bibtex_reference")
        ref["value_path"] = f"bibtex:{entry.get('key') or number}"
        for field, key in (("title", "title"), ("year", "year"), ("doi", "doi"),
                           ("venue", "journal"), ("url", "url")):
            if entry.get(key):
                raw: Any = entry[key]
                if field == "year":
                    year_match = re.search(r"\b(?:18|19|20|21)\d{2}\b", raw)
                    raw = int(year_match.group(0)) if year_match else raw
                index.metadata(ref, field, raw, f"bibtex:{entry.get('key')}/{key}", raw_text=entry[key], method="bibtex_metadata")
        if entry.get("booktitle") and not ref.get("venue"):
            index.metadata(ref, "venue", entry["booktitle"], f"bibtex:{entry.get('key')}/booktitle", method="bibtex_metadata")
        if author_text:
            authors = [normalize_ws(a.replace("{", "").replace("}", "")) for a in re.split(r"\s+and\s+", author_text) if normalize_ws(a)]
            index.metadata(ref, "authors", authors, f"bibtex:{entry.get('key')}/author", raw_text=author_text, method="bibtex_metadata")
        if entry.get("abstract"):
            index.anchor(ref, "abstract", entry["abstract"], section="Abstract", kind="abstract", method="bibtex_metadata", path=f"bibtex:{entry.get('key')}/abstract")
            index.level(ref, "abstract_only")
        index.reference(ref, entry.get("key"))


def _ris(index: _Index, parent: dict, text: str) -> None:
    entries, current = [], {}
    def finish() -> None:
        nonlocal current
        if current:
            entries.append(current)
            current = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Z0-9]{2})\s+-\s+(.*)$", line)
        if not match:
            continue
        tag, value = match.groups()
        if tag == "TY":
            finish()
        if tag == "ER":
            finish()
            continue
        current.setdefault(tag, []).append(normalize_ws(value))
    finish()
    if not entries:
        index.warn("unreadable", "No RIS records could be parsed.", parent)
    for number, entry in enumerate(entries, 1):
        ref = _reference_source(index, parent, f"ris:{(entry.get('ID') or entry.get('AN') or [number])[0]}:{number}", "ris_reference")
        ref["value_path"] = f"ris:record:{number}"
        mapping = {"title": ("TI", "T1", "CT"), "year": ("PY", "Y1"), "doi": ("DO",),
                   "venue": ("JO", "JF", "T2"), "url": ("UR",)}
        for field, tags in mapping.items():
            value = next((entry[tag][0] for tag in tags if entry.get(tag)), None)
            if value:
                if field == "year":
                    match = re.search(r"\b(?:18|19|20|21)\d{2}\b", value)
                    value = int(match.group(0)) if match else value
                index.metadata(ref, field, value, f"ris:record:{number}/{tags[0]}", method="ris_metadata")
        authors = entry.get("AU", []) + entry.get("A1", [])
        if authors:
            index.metadata(ref, "authors", authors, f"ris:record:{number}/AU", raw_text="; ".join(authors), method="ris_metadata")
        if entry.get("AB"):
            abstract = " ".join(entry["AB"])
            index.anchor(ref, "abstract", abstract, section="Abstract", kind="abstract", method="ris_metadata", path=f"ris:record:{number}/AB")
            index.level(ref, "abstract_only")
        index.reference(ref, (entry.get("ID") or [None])[0])


def _parsed_pdf(index: _Index, source: dict, doc: dict) -> None:
    source["source_format"] = "pdf"
    source["page_basis"] = "physical_pdf_page_1_based"
    source["pdf_status"] = doc.get("status")
    source["pdf_input_path"] = (doc.get("input") or {}).get("path")
    for warning in doc.get("warnings", []) or []:
        if isinstance(warning, str):
            index.warn("unreadable", "PDF parser warning: " + warning, source)
    for error in doc.get("errors", []) or []:
        if isinstance(error, str):
            index.warn("unreadable", "PDF parser error: " + error, source)
    tables = doc.get("tables", [])
    _add_tables(index, source, tables, "/tables")
    for page in doc.get("pages", []) or []:
        if not isinstance(page, dict):
            continue
        page_number = page.get("page")
        blocks = page.get("blocks", [])
        if not isinstance(blocks, list):
            continue
        by_id = {str(block.get("id")): block for block in blocks if isinstance(block, dict) and block.get("id") is not None}
        ordered = []
        for bid in page.get("reading_order", []) or []:
            block = by_id.get(str(bid))
            if block and block not in ordered:
                ordered.append(block)
        ordered.extend(block for block in blocks if isinstance(block, dict) and block not in ordered)
        current_section = "PDF Front Matter / Opening"
        for order_number, block in enumerate(ordered):
            text = block.get("text", "")
            if not isinstance(text, str) or not text.strip() or block.get("kind") in {"header", "footer", "image"}:
                continue
            kind = str(block.get("kind") or "paragraph")
            is_heading = kind in {"heading", "title", "section_header"} or (kind != "title" and len(normalize_ws(text)) <= 140 and bool(_HEADING.match(normalize_ws(text))))
            if is_heading:
                current_section = normalize_ws(text)
            original = block.get("id") or f"p{int(page_number or 0):04d}-b{order_number + 1:04d}"
            index.anchor(source, original, text, section=current_section, kind="heading" if is_heading else kind,
                         page=page_number if isinstance(page_number, int) else None,
                         bbox=block.get("bbox"), method=str(block.get("source") or "pdf_block"),
                         path=f"/pages/{page_number}/blocks/{original}",
                         extra={"reading_order": order_number,
                                "suppressed_from_body": bool(block.get("suppressed_from_body")),
                                "table_id": block.get("table_id")})
            index.level(source, "full_text")
    if (doc.get("status") not in (None, "success")) and not source["anchor_ids"]:
        source["status"] = "unreadable"


def _parse_pdf_file(index: _Index, source: dict, path: Path, parser: Path, started: float) -> None:
    remaining = PDF_PACKAGE_BUDGET_SECONDS - index.pdf_seconds_used
    if remaining <= 0:
        source["status"] = "unreadable"
        index.warn("unreadable", "Package PDF parsing budget exhausted (180 seconds).", source)
        return
    with tempfile.TemporaryDirectory(prefix="source-index-pdf-") as temp_dir:
        out_dir = Path(temp_dir) / "parsed"
        # Leave conservative headroom for process startup, JSON loading, and temp cleanup.
        bounded = max(0.1, remaining - 1.0)
        command = [sys.executable, str(parser), str(path.resolve()), "--out", str(out_dir),
                   "--time-budget", str(bounded)]
        began = time.monotonic()
        try:
            completed = subprocess.run(command, capture_output=True, text=True,
                                       timeout=bounded, check=False)
        except subprocess.TimeoutExpired:
            source["status"] = "unreadable"
            index.warn("unreadable", "PDF parsing timed out; shared package budget applies.", source)
            return
        finally:
            index.pdf_seconds_used = min(PDF_PACKAGE_BUDGET_SECONDS,
                                         index.pdf_seconds_used + max(0.0, time.monotonic() - began))
        document = out_dir / "document.json"
        if not document.is_file():
            source["status"] = "unreadable"
            err = normalize_ws(completed.stderr)[-500:]
            index.warn("unreadable", "PDF parser did not produce document.json" + (": " + err if err else "."), source)
            return
        try:
            doc = _json_load(document)
            if not isinstance(doc, dict):
                raise ValueError("PDF parser document root is not an object")
            _parsed_pdf(index, source, doc)
            if completed.returncode != 0 and not source["anchor_ids"]:
                source["status"] = "unreadable"
                index.warn("unreadable", f"PDF parser exited with status {completed.returncode}.", source)
        except Exception as exc:
            source["status"] = "unreadable"
            index.warn("unreadable", "Could not consume PDF parser output (" + type(exc).__name__ + ").", source)


def _source_paths(spec: str | Path) -> tuple[list[Path], Path]:
    value = str(spec)
    candidate = Path(value)
    if "," in value and not candidate.exists():
        roots = [Path(part.strip()).resolve() for part in value.split(",") if part.strip()]
        if not roots:
            raise FileNotFoundError("No source paths supplied.")
        missing = [str(path) for path in roots if not path.exists()]
        if missing:
            raise FileNotFoundError("Input path does not exist: " + ", ".join(missing))
        common = Path(os.path.commonpath([str(p if p.is_dir() else p.parent) for p in roots]))
        return roots, common
    if not candidate.exists():
        raise FileNotFoundError(f"Input path does not exist: {candidate}")
    root = candidate.resolve()
    if root.is_file():
        return [root], root.parent
    found = []
    for directory, dirs, files in os.walk(root):
        dirs[:] = sorted(name for name in dirs if name.casefold() not in _SKIP_DIRS and not name.startswith("."))
        base = Path(directory)
        for name in sorted(files):
            path = base / name
            if name.casefold() in _SKIP_FILES or path.suffix.casefold() not in _SUFFIXES or path.is_symlink():
                continue
            # Do not ingest generated parser/render output even when placed below input.
            if any(part.casefold() in _SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
                continue
            found.append(path.resolve())
    return found, root


def build_scaffold(input_spec: str | Path, case_id: str | None = None) -> dict[str, Any]:
    paths, root = _source_paths(input_spec)
    index = _Index(case_id)
    parser = Path(__file__).resolve().with_name("parse_pdf.py")
    for path in paths:
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:
            relative = path.name
        fmt = path.suffix.lower().lstrip(".") or "text"
        source = index.source(relative, fmt, raw_path=str(path.resolve()))
        try:
            source["source_sha256"] = _sha_file(path)
            suffix = path.suffix.lower()
            if suffix == ".pdf":
                if not parser.is_file():
                    source["status"] = "unreadable"
                    index.warn("unreadable", "Same-directory parse_pdf.py was not found.", source)
                else:
                    _parse_pdf_file(index, source, path, parser, time.monotonic())
            elif suffix == ".json":
                _parse_json(index, source, _json_load(path))
            elif suffix in {".xml", ".nxml"}:
                _jats(index, source, path)
            elif suffix == ".docx":
                _docx(index, source, path)
            elif suffix == ".bib":
                _bibtex(index, source, path.read_text(encoding="utf-8-sig"))
            elif suffix == ".ris":
                _ris(index, source, path.read_text(encoding="utf-8-sig"))
            else:
                _markdown(index, source, path.read_text(encoding="utf-8-sig"), "markdown_text")
            if source["status"] == "success" and not source["anchor_ids"] and not source["metadata_evidence"] and not source["tables"]:
                source["status"] = "unreadable"
                index.warn("missing_material", "Supported source contained no readable text or bibliographic metadata.", source)
            if source["status"] == "unreadable" and not source["warnings"]:
                index.warn("unreadable", "Source could not be indexed.", source)
        except Exception as exc:
            source["status"] = "unreadable"
            index.warn("unreadable", f"Source could not be parsed ({type(exc).__name__}).", source)
    if not paths:
        index.warn("missing_material", "No supported source files found in the input package.")
    sources = index.data["sources"]
    file_sources = [s for s in sources if not s.get("parent_source_id")]
    index.data["source_status"] = "success" if any(s["anchor_ids"] for s in file_sources) else "partial"
    index.data["paper_metadata"] = file_sources[0] if file_sources else {
        "source_id": None, "source_path": str(input_spec), "source_sha256": None,
        "source_format": "unknown", "page_basis": "unpaginated", "source_role": "unclassified"}
    index.data["note"] = ("Complete, uncapped supplied-material index. Sources are distinct from candidate references; "
                           "the reading agent must classify source_role. Metadata-only entries support bibliographic "
                           "identification only, never scientific claims.")
    return index.data


def dump_sections_for_reading(scaffold: dict[str, Any], section_filter: str | None = None) -> dict[str, Any]:
    anchor_map = {str(item.get("anchor_id")): item for item in scaffold.get("anchors", [])
                  if isinstance(item, dict) and item.get("anchor_id")}
    wanted = {part.strip() for part in section_filter.split(",") if part.strip()} if section_filter and section_filter.strip() else None
    sections = []
    for sec in scaffold.get("section_outline", []) or []:
        if not isinstance(sec, dict):
            continue
        sid, title = str(sec.get("section_id") or ""), str(sec.get("title") or "")
        if wanted is not None and sid not in wanted and title not in wanted:
            continue
        anchors = []
        for aid in sec.get("anchor_ids", []):
            item = anchor_map.get(str(aid))
            if item:
                anchors.append(copy.deepcopy(item))
        sections.append({"section_id": sid, "source_id": sec.get("source_id"),
                         "source_path": sec.get("source_path"), "title": title,
                         "page_start": sec.get("page_start"), "page_end": sec.get("page_end"),
                         "anchor_count": len(anchors), "anchors": anchors})
    return {"schema_version": scaffold.get("schema_version"), "case_id": scaffold.get("case_id"),
            "source_status": scaffold.get("source_status"), "sources": copy.deepcopy(scaffold.get("sources", [])),
            "candidate_references": copy.deepcopy(scaffold.get("candidate_references", [])),
            "tables": copy.deepcopy(scaffold.get("tables", [])),
            "warnings": copy.deepcopy(scaffold.get("warnings", [])),
            "warning_details": copy.deepcopy(scaffold.get("warning_details", [])),
            "total_sections_returned": len(sections), "sections": sections}


def render_dump_sections_md(dump_obj: dict[str, Any]) -> str:
    lines = ["# Full Supplied-Source Reading Pack", "",
             "> Complete, uncapped index. Metadata-only sources are bibliographic records, not claim evidence.", ""]
    sources = dump_obj.get("sources") or []
    if sources:
        lines.extend(["## Sources", ""])
        for source in sources:
            if isinstance(source, dict):
                lines.append(f"- `{source.get('source_id')}` — `{source.get('source_path')}` ({source.get('source_format')}; role={source.get('source_role')}; content={source.get('content_level')}; status={source.get('status')})")
        lines.append("")
    refs = dump_obj.get("candidate_references") or []
    if refs:
        lines.extend(["## Candidate References", ""])
        for ref in refs:
            if not isinstance(ref, dict):
                continue
            lines.append(f"- **{ref.get('title') or '[title not supplied]'}** — source `{ref.get('source_id')}`, anchors: {', '.join(ref.get('anchor_ids') or []) or '[none]'}")
            if ref.get("metadata_only"):
                lines.append("  - Metadata only; cannot support scientific claims.")
        lines.append("")
    for section in dump_obj.get("sections", []) or []:
        page_text = f" (physical pages {section.get('page_start')}–{section.get('page_end')})" if section.get("page_start") is not None else " (unpaginated)"
        lines.extend([f"## [{section.get('section_id')}] {section.get('title')}{page_text}", ""])
        for anchor in section.get("anchors", []) or []:
            page = f"physical page {anchor['page']}" if anchor.get("page") is not None else "page unreported"
            bbox = "" if anchor.get("bbox") is None else f", bbox={json.dumps(anchor['bbox'], ensure_ascii=False)}"
            flag = " [metadata only; not claim evidence]" if not anchor.get("scientific_evidence", True) else ""
            lines.append(f"- **`{anchor.get('anchor_id')}`** (`source_id={anchor.get('source_id')}`, {page}{bbox}, `{anchor.get('kind')}`){flag}: {anchor.get('text', '')}")
        lines.append("")
    if dump_obj.get("tables"):
        lines.extend(["## Document-Level Tables", ""])
        for table in dump_obj["tables"]:
            lines.append(f"- `{table.get('table_id')}` from `{table.get('source_path')}`: {json.dumps(table, ensure_ascii=False)}")
        lines.append("")
    if dump_obj.get("warnings"):
        lines.extend(["## Warnings", ""])
        lines.extend(f"- {warning}" for warning in dump_obj["warnings"])
        lines.append("")
    return "\n".join(lines)


def search_scaffold(scaffold: dict[str, Any], query: str, limit: int = 12) -> dict[str, Any]:
    norm_q = normalize_ws(query).casefold()
    terms = list(dict.fromkeys(re.findall(r"[\w\-\.]+", norm_q)))
    matches = []
    for anchor in scaffold.get("anchors", []):
        text = str(anchor.get("text", ""))
        folded = normalize_ws(text).casefold()
        exact = bool(norm_q) and norm_q in folded
        hits = sum(folded.count(term) for term in terms if term)
        if exact or hits:
            score = (10.0 if exact else 0.0) + hits / math.sqrt(max(1, len(text)))
            matches.append({"anchor_id": anchor.get("anchor_id"), "source_id": anchor.get("source_id"),
                            "source_path": anchor.get("source_path"), "page": anchor.get("page"),
                            "section_id": anchor.get("section_id"), "section_title": anchor.get("section_title"),
                            "kind": anchor.get("kind"), "scientific_evidence": anchor.get("scientific_evidence", True),
                            "numeric_tokens": anchor.get("numeric_tokens", []),
                            "retrieval_score": round(score, 4), "text": text})
    matches.sort(key=lambda item: (-item["retrieval_score"], item.get("page") or 0, item["anchor_id"] or ""))
    return {"query": query, "total_matches": len(matches), "results": matches[:max(0, limit)],
            "note": "Lexical retrieval across supplied source anchors; results are not scientific conclusions."}


def inspect_anchor_with_context(scaffold: dict[str, Any], anchor_id: str, context_window: int = 1) -> dict[str, Any]:
    anchors = scaffold.get("anchors", [])
    for idx, item in enumerate(anchors):
        if item.get("anchor_id") == anchor_id or item.get("paragraph_id") == anchor_id:
            source_id = item.get("source_id")
            same_source = [a for a in anchors if a.get("source_id") == source_id]
            position = next(i for i, a in enumerate(same_source) if a.get("anchor_id") == item.get("anchor_id"))
            window = max(0, context_window)
            return {"target_anchor": item, "neighbors_before": same_source[max(0, position-window):position],
                    "neighbors_after": same_source[position+1:position+window+1]}
    return {"error": "anchor_not_found", "anchor_id": anchor_id}
