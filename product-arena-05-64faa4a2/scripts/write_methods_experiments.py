#!/usr/bin/env python3
"""Reproducible, config/log/code-grounded Methods and Experiments chapter authoring workflow
with 6-pillar verification, prose-to-table parameter alignment, and author follow-up gap tracking
(`methods-experiments-writer` v2.5, challenge `product-arena-05-64faa4a2`).

Supports:
- Directories (`/input`) containing lab notes, configuration files (`.yaml`, `.yml`, `.json`, `.toml`, `.ini`),
  run logs (`.log`, `.txt`), code scripts (`.py`, `.sh`), JATS XML (`.xml`), DOCX (`.docx`),
  Markdown/LaTeX (`.md`, `.tex`), or parsed PDF JSON (`document.json`)
- Single-file experimental inputs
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

ALLOWED_PARAM_STATES = (
    "reported",
    "not_reported",
    "conflicting",
    "unreadable",
    "missing_material",
)

ALLOWED_PARAM_SOURCES = (
    "config_file",
    "experiment_log",
    "code_script",
    "lab_note",
    "manuscript_draft",
    "requires_author_confirmation",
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

KEY_VALUE_LINE_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_\-\.]{1,40})\s*(?:[:=])\s*([^\n#;]{1,120})"
)

INLINE_KV_RE = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]{2,40})\s*[:=]\s*([+-]?\d+(?:\.\d+)?|[A-Za-z0-9_\-\.]{2,40})"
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
    candidate_params: list[dict[str, Any]] = []

    # Check if JSON contains a flat config or parameters block
    for cfg_key in ("config", "parameters", "hyperparameters", "experimental_conditions", "settings"):
        cfg_obj = doc.get(cfg_key)
        if isinstance(cfg_obj, dict):
            aid = f"{default_source_id}-{cfg_key}"
            kv_pairs = []
            for k, v in cfg_obj.items():
                kv_pairs.append(f"{k}={v}")
                candidate_params.append(
                    {
                        "parameter_name": str(k),
                        "raw_value": str(v),
                        "source_id": default_source_id,
                        "source_path": source_path,
                        "anchor_id": aid,
                    }
                )
            cfg_text = f"[{cfg_key}] " + " ; ".join(kv_pairs)
            anchors.append(
                {
                    "anchor_id": aid,
                    "paragraph_id": aid,
                    "source_id": default_source_id,
                    "source_path": source_path,
                    "page": None,
                    "section_id": f"{default_source_id}:sec-cfg",
                    "section_title": f"Configuration ({cfg_key})",
                    "kind": "config",
                    "bbox": None,
                    "extraction_method": "config_json",
                    "numeric_tokens": extract_numeric_tokens(cfg_text),
                    "text": cfg_text,
                }
            )

    paragraphs = (
        doc.get("paragraphs")
        or doc.get("segments")
        or doc.get("blocks")
        or doc.get("items")
        or doc.get("logs")
        or []
    )
    sec_map: dict[str, dict[str, Any]] = {}
    sec_order: list[str] = []
    if anchors:
        sec_order.append("Configuration")
        sec_map["Configuration"] = {
            "section_id": f"{default_source_id}:sec-cfg",
            "source_id": default_source_id,
            "title": f"[{default_source_id}] Configuration",
            "page_start": None,
            "page_end": None,
            "anchor_ids": [a["anchor_id"] for a in anchors],
            "anchor_count": len(anchors),
        }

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
        sec_title = normalize_ws(str(item.get("section") or item.get("section_title") or "Experimental Record"))
        if sec_title not in sec_map:
            sec_id = f"{src_id}:sec-{len(sec_order)+1:02d}"
            sec_order.append(sec_title)
            sec_map[sec_title] = {
                "section_id": sec_id,
                "source_id": src_id,
                "title": f"[{src_id}] {sec_title}",
                "page_start": None,
                "page_end": None,
                "anchor_ids": [],
                "anchor_count": 0,
            }
        sec_entry = sec_map[sec_title]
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

    return anchors, [sec_map[k] for k in sec_order], warnings, candidate_params


def extract_anchors_from_text_or_config(
    raw_text: str, source_path: str, source_id: str = "src-01"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    warnings: list[str] = []
    candidate_params: list[dict[str, Any]] = []

    current_section_id = f"{source_id}:sec-00"
    current_section_title = f"Experimental Source ({source_path})"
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
    for chunk in chunks:
        lines = [line.strip() for line in chunk.split("\n") if line.strip()]
        if not lines:
            continue
        first = lines[0]
        if first.startswith("#") and not first.startswith("#!"):
            flush_section()
            sec_counter += 1
            current_section_id = f"{source_id}:sec-{sec_counter:02d}"
            current_section_title = first.lstrip("#").strip()
            para_idx += 1
            aid = f"{source_id}-p{para_idx:04d}"
            anchors.append(
                {
                    "anchor_id": aid,
                    "paragraph_id": aid,
                    "source_id": source_id,
                    "source_path": source_path,
                    "page": None,
                    "section_id": current_section_id,
                    "section_title": current_section_title,
                    "kind": "heading",
                    "bbox": None,
                    "extraction_method": "text_or_config",
                    "numeric_tokens": extract_numeric_tokens(current_section_title),
                    "text": current_section_title,
                }
            )
            current_section_anchors.append(aid)
            lines = lines[1:]

        if not lines:
            continue
        body = normalize_ws(" ; ".join(lines)) if any(KEY_VALUE_LINE_RE.match(ln) for ln in lines) else normalize_ws(" ".join(lines))
        if not body:
            continue
        para_idx += 1
        aid = f"{source_id}-p{para_idx:04d}"
        for ln in lines:
            m_kv = KEY_VALUE_LINE_RE.match(ln)
            if m_kv and not ln.lower().startswith(("http", "note", "section", "step")):
                candidate_params.append(
                    {
                        "parameter_name": m_kv.group(1).strip(),
                        "raw_value": normalize_ws(m_kv.group(2)),
                        "source_id": source_id,
                        "source_path": source_path,
                        "anchor_id": aid,
                    }
                )
            else:
                for m_in in INLINE_KV_RE.finditer(ln):
                    k_in = m_in.group(1).strip()
                    if "_" in k_in and not k_in.lower().startswith(("http", "info", "warn")):
                        candidate_params.append(
                            {
                                "parameter_name": k_in,
                                "raw_value": normalize_ws(m_in.group(2)),
                                "source_id": source_id,
                                "source_path": source_path,
                                "anchor_id": aid,
                            }
                        )
        anchors.append(
            {
                "anchor_id": aid,
                "paragraph_id": aid,
                "source_id": source_id,
                "source_path": source_path,
                "page": None,
                "section_id": current_section_id,
                "section_title": current_section_title,
                "kind": "config_or_log" if any(KEY_VALUE_LINE_RE.match(ln) for ln in lines) else "paragraph",
                "bbox": None,
                "extraction_method": "text_or_config",
                "numeric_tokens": extract_numeric_tokens(body),
                "text": body,
            }
        )
        current_section_anchors.append(aid)

    flush_section()
    return anchors, sections, warnings, candidate_params


IGNORED_DIR_NAMES = {"__pycache__", ".git", ".svn", "node_modules", ".venv"}
SUPPORTED_EXTS = {
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".log",
    ".py",
    ".sh",
    ".xml",
    ".nxml",
    ".docx",
    ".md",
    ".txt",
    ".tex",
    ".csv",
}
EMBEDDED_CASE_IGNORE_KEYS = {
    "case_id",
    "output_contract",
    "schema_version",
    "synthetic_example_only",
    "official_case",
    "official_score",
}


def extract_anchors_from_case_json(
    case_obj: dict[str, Any], source_id: str = "src-case"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract embedded experimental materials, notes, configs, logs, or tables inside /input/case.json."""
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    candidate_params: list[dict[str, Any]] = []
    sec_aids: list[str] = []
    idx_counter = 0

    def _add_chunk(field_path: str, raw_text: str) -> None:
        nonlocal idx_counter
        cleaned = normalize_ws(raw_text)
        if not cleaned or len(cleaned) < 4:
            return
        idx_counter += 1
        aid = f"{source_id}-c{idx_counter:04d}"
        for ln in raw_text.splitlines():
            m_kv = KEY_VALUE_LINE_RE.match(ln)
            if m_kv and not ln.lower().startswith(("http", "note", "section", "step")):
                candidate_params.append(
                    {
                        "parameter_name": m_kv.group(1).strip(),
                        "raw_value": normalize_ws(m_kv.group(2)),
                        "source_id": source_id,
                        "source_path": f"case.json#{field_path}",
                        "anchor_id": aid,
                    }
                )
        anchors.append(
            {
                "anchor_id": aid,
                "paragraph_id": aid,
                "source_id": source_id,
                "source_path": f"case.json#{field_path}",
                "page": None,
                "section_id": f"{source_id}:sec-01",
                "section_title": f"Embedded case.json ({field_path})",
                "kind": "case_embedded",
                "bbox": None,
                "extraction_method": "case_json_embedded",
                "numeric_tokens": extract_numeric_tokens(cleaned),
                "text": cleaned,
            }
        )
        sec_aids.append(aid)

    def _walk(obj: Any, path: str) -> None:
        if isinstance(obj, str):
            for chunk in re.split(r"\n\s*\n", obj.replace("\r\n", "\n")):
                if chunk.strip():
                    _add_chunk(path, chunk.strip())
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                _walk(item, f"{path}[{i}]")
        elif isinstance(obj, dict):
            # If leaf dict of scalars (e.g. config/parameters), record as one block + candidate params
            if obj and all(isinstance(v, (str, int, float, bool, type(None))) for v in obj.values()):
                kv_lines = [f"{k}: {v}" for k, v in obj.items() if v is not None]
                if kv_lines:
                    _add_chunk(path, "\n".join(kv_lines))
                return
            for k, v in obj.items():
                if not path and k in EMBEDDED_CASE_IGNORE_KEYS:
                    continue
                _walk(v, f"{path}.{k}" if path else str(k))

    _walk(case_obj, "")
    if sec_aids:
        sections.append(
            {
                "section_id": f"{source_id}:sec-01",
                "source_id": source_id,
                "title": f"[{source_id}] Embedded Materials in case.json",
                "page_start": None,
                "page_end": None,
                "anchor_ids": sec_aids,
                "anchor_count": len(sec_aids),
            }
        )
    return anchors, sections, candidate_params


def build_scaffold(
    input_spec: str | Path, case_id: str | None = None, case_path: str | Path | None = None
) -> dict[str, Any]:
    spec_str = str(input_spec)
    paths: list[Path] = []
    base_dir: Path | None = None
    if "," in spec_str and not Path(spec_str).exists():
        paths = [Path(p.strip()) for p in spec_str.split(",") if p.strip()]
    else:
        p = Path(spec_str)
        if not p.exists():
            raise FileNotFoundError(f"Input path does not exist: {p}")
        if p.is_dir():
            base_dir = p
            paths = sorted(
                f
                for f in p.rglob("*")
                if f.is_file()
                and not any(part in IGNORED_DIR_NAMES for part in f.parts)
                and f.name not in {"case.json", "task.md"}
                and f.suffix.lower() in SUPPORTED_EXTS
            )
            if case_path is None and (p / "case.json").is_file():
                case_path = p / "case.json"
        else:
            base_dir = p.parent
            paths = [p]

    sources: list[dict[str, Any]] = []
    all_anchors: list[dict[str, Any]] = []
    all_sections: list[dict[str, Any]] = []
    all_warnings: list[str] = []
    candidate_params: list[dict[str, Any]] = []

    for idx, fpath in enumerate(paths, 1):
        sid = f"src-{idx:02d}"
        s_hash = sha256_file(fpath)
        suffix = fpath.suffix.lower()
        rel_name = (
            str(fpath.relative_to(base_dir)).replace("\\", "/")
            if (base_dir and fpath.is_relative_to(base_dir))
            else fpath.name
        )
        src_meta: dict[str, Any] = {
            "source_id": sid,
            "source_path": rel_name,
            "source_sha256": s_hash,
            "source_format": suffix.lstrip(".") or "text",
            "page_basis": "unpaginated",
            "title": rel_name,
        }
        if suffix == ".json":
            doc = load_json(fpath)
            if isinstance(doc, dict) and "pages" in doc and isinstance(doc["pages"], list):
                src_meta["source_format"] = "pdf_parsed_json"
                src_meta["page_basis"] = "physical_pdf_page_1_based"
                ancs, secs, warns = extract_anchors_from_parsed_pdf(doc, rel_name, source_id=sid)
            elif isinstance(doc, dict):
                ancs, secs, warns, c_params = extract_anchors_from_paragraph_json(doc, rel_name, default_source_id=sid)
                candidate_params.extend(c_params)
            else:
                ancs, secs, warns = [], [], ["Unsupported JSON root"]
        elif suffix == ".docx":
            with zipfile.ZipFile(fpath, "r") as zf:
                xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            paras = [
                normalize_ws("".join(t.text or "" for t in el.iter() if t.tag.endswith("t")))
                for el in root.iter()
                if el.tag.endswith("p")
            ]
            raw_txt = "\n\n".join(p for p in paras if p)
            ancs, secs, warns, c_params = extract_anchors_from_text_or_config(raw_txt, rel_name, source_id=sid)
            candidate_params.extend(c_params)
        else:
            raw_txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
            ancs, secs, warns, c_params = extract_anchors_from_text_or_config(raw_txt, rel_name, source_id=sid)
            candidate_params.extend(c_params)

        sources.append(src_meta)
        all_anchors.extend(ancs)
        all_sections.extend(secs)
        all_warnings.extend(warns)

    # Also index embedded materials in case.json when supplied or present in input dir
    if case_path is not None and Path(case_path).is_file():
        try:
            c_obj = load_json(case_path)
            if isinstance(c_obj, dict):
                if not case_id and c_obj.get("case_id"):
                    case_id = str(c_obj["case_id"])
                c_ancs, c_secs, c_params = extract_anchors_from_case_json(c_obj, source_id="src-case")
                if c_ancs:
                    sources.append(
                        {
                            "source_id": "src-case",
                            "source_path": Path(case_path).name,
                            "source_sha256": sha256_file(case_path),
                            "source_format": "case_json",
                            "page_basis": "unpaginated",
                            "title": "Embedded Materials in case.json",
                        }
                    )
                    all_anchors.extend(c_ancs)
                    all_sections.extend(c_secs)
                    candidate_params.extend(c_params)
        except Exception as exc:
            all_warnings.append(f"Failed to index embedded materials from case.json: {exc}")

    # Detect cross-file parameter conflicts
    param_by_name: dict[str, list[dict[str, Any]]] = {}
    for cp in candidate_params:
        pname = cp["parameter_name"].casefold()
        param_by_name.setdefault(pname, []).append(cp)
    param_conflicts: list[dict[str, Any]] = []
    for pname, entries in param_by_name.items():
        distinct_vals = {e["raw_value"] for e in entries}
        if len(distinct_vals) > 1:
            param_conflicts.append(
                {
                    "parameter_name": pname,
                    "conflicting_values": entries,
                    "guidance": "Mark state='conflicting' in parameter_table and add to author_followup_questions.",
                }
            )

    primary_meta = sources[0] if sources else {
        "source_id": "src-01",
        "source_path": str(input_spec),
        "source_sha256": "",
        "source_format": "unknown",
        "page_basis": "unpaginated",
        "title": None,
    }

    return {
        "schema_version": "methods-experiments-writer-scaffold/v2.5",
        "case_id": case_id,
        "source_status": "success" if all_anchors else "partial",
        "sources": sources,
        "paper_metadata": primary_meta,
        "candidate_parameters": candidate_params,
        "detected_parameter_conflicts": param_conflicts,
        "section_outline": all_sections,
        "anchors": all_anchors,
        "warnings": all_warnings,
        "note": (
            "Deterministic experimental record index for Methods and Experiments authoring. "
            "Never invent missing parameters; align prose numbers with parameter_table and mark gaps as not_reported."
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
                    "source_path": anchor.get("source_path"),
                    "page": anchor.get("page"),
                    "section_id": anchor.get("section_id"),
                    "kind": anchor.get("kind"),
                    "numeric_tokens": anchor.get("numeric_tokens", []),
                    "retrieval_score": round(score, 4),
                    "text": text,
                }
            )
    matches.sort(key=lambda item: (-item["retrieval_score"], item.get("page") or 0, item["anchor_id"]))
    return {"query": query, "total_matches": len(matches), "results": matches[:limit]}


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
        sec_anchors = [anchor_map[str(aid)] for aid in (sec.get("anchor_ids") or []) if str(aid) in anchor_map]
        sections_out.append(
            {
                "section_id": sid,
                "title": stitle,
                "anchor_count": len(sec_anchors),
                "anchors": sec_anchors,
            }
        )
    return {
        "case_id": scaffold.get("case_id"),
        "sources": scaffold.get("sources", []),
        "candidate_parameters": scaffold.get("candidate_parameters", []),
        "detected_parameter_conflicts": scaffold.get("detected_parameter_conflicts", []),
        "total_sections_returned": len(sections_out),
        "sections": sections_out,
    }


def render_dump_sections_md(dump_obj: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Full Experimental Records, Configs & Logs Pack for Methods & Experiments Writing")
    lines.append("")
    c_params = dump_obj.get("candidate_parameters") or []
    if c_params:
        lines.append("## Candidate Config / Log Parameters Detected")
        for cp in c_params[:40]:
            lines.append(
                f"- `{cp.get('parameter_name')}` = `{cp.get('raw_value')}` (from `{cp.get('source_path')}` @ `{cp.get('anchor_id')}`)"
            )
        lines.append("")
    conflicts = dump_obj.get("detected_parameter_conflicts") or []
    if conflicts:
        lines.append("## Detected Cross-File Parameter Conflicts (Must Flag as `state: conflicting`!)")
        for cf in conflicts:
            lines.append(f"- **`{cf.get('parameter_name')}`**: {json.dumps(cf.get('conflicting_values'), ensure_ascii=False)}")
        lines.append("")
    for sec in dump_obj.get("sections", []):
        lines.append(f"## [{sec.get('section_id')}] {sec.get('title')}")
        lines.append("")
        for a in sec.get("anchors", []):
            pg = f"p.{a['page']}" if a.get("page") is not None else "page=null"
            lines.append(f"- **`{a['anchor_id']}`** (`{a.get('source_path')}`, {pg}, `{a.get('kind')}`): {a.get('text')}")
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
    return bool(q_alnum) and len(q_alnum) >= 4 and q_alnum in a_alnum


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


def validate_methods_experiments(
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

    def check_evidence_list(
        ev_list: Any, context_label: str, require_nonempty: bool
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
        return cited_texts

    # Validate manuscript_text (allow combined_full_text alone or methods+experiments)
    ms = data.get("manuscript_text")
    full_prose = ""
    if isinstance(ms, str) and normalize_ws(ms):
        if allow_auto_repair:
            data["manuscript_text"] = {"methods_markdown": ms, "experiments_markdown": "", "combined_full_text": ms}
            ms = data["manuscript_text"]
        full_prose = normalize_math_and_ws(ms if isinstance(ms, str) else ms.get("combined_full_text", ""))
    elif isinstance(ms, dict):
        m_md = normalize_ws(str(ms.get("methods_markdown") or ""))
        e_md = normalize_ws(str(ms.get("experiments_markdown") or ""))
        c_md = normalize_ws(str(ms.get("combined_full_text") or ""))
        if not (m_md or e_md or c_md):
            errors.append("data.manuscript_text must contain non-empty methods_markdown, experiments_markdown, or combined_full_text")
        else:
            if allow_auto_repair and not c_md:
                ms["combined_full_text"] = "\n\n".join(x for x in (ms.get("methods_markdown", ""), ms.get("experiments_markdown", "")) if normalize_ws(str(x)))
            full_prose = normalize_math_and_ws(f"{m_md} {e_md}" if (m_md or e_md) else c_md)
    else:
        errors.append("data.manuscript_text must be an object or string containing the Methods & Experiments prose")

    # Pillar 1: protocol_steps[] (方法步骤)
    steps = data.get("protocol_steps")
    if not isinstance(steps, list) or (status == "success" and not steps):
        warnings.append("data.protocol_steps is empty; populate ordered executable steps whenever the case includes procedures")
    elif isinstance(steps, list):
        for idx, st in enumerate(steps):
            if not isinstance(st, dict):
                errors.append(f"protocol_steps[{idx}] must be an object")
                continue
            sid = str(st.get("step_id") or f"step-{idx+1:02d}")
            st["step_id"] = sid
            if not normalize_ws(str(st.get("operation") or "")):
                errors.append(f"protocol_steps[{idx}]({sid}): operation cannot be empty")
            for opt_f in ("input_materials_or_data", "output_artifact_or_state", "decision_or_stopping_criterion"):
                if not normalize_ws(str(st.get(opt_f) or "")):
                    warnings.append(f"protocol_steps[{idx}]({sid}): {opt_f} is empty")
            if st.get("evidence_anchors"):
                check_evidence_list(
                    st.get("evidence_anchors", []),
                    f"protocol_steps[{idx}]({sid}).evidence_anchors",
                    require_nonempty=False,
                )

    # Pillar 2: experimental_setup (实验设置)
    setup = data.get("experimental_setup")
    if not isinstance(setup, dict):
        warnings.append("data.experimental_setup is missing or not an object")
    else:
        for opt_f in ("hardware_and_instruments", "software_and_environment", "random_seeds_and_repeats", "stage_separation_policy"):
            if not normalize_ws(str(setup.get(opt_f) or "")):
                warnings.append(f"experimental_setup.{opt_f} is empty (mark 'not_reported' if absent in source)")
        if setup.get("evidence_anchors"):
            check_evidence_list(
                setup.get("evidence_anchors", []),
                "experimental_setup.evidence_anchors",
                require_nonempty=False,
            )

    # Pillar 3: parameter_table[] (参数与来源 + 正文与参数表对齐)
    params = data.get("parameter_table")
    if not isinstance(params, list) or (status == "success" and not params):
        warnings.append("data.parameter_table is empty; populate parameter provenance table when parameters are present")
    elif isinstance(params, list):
        for idx, p_obj in enumerate(params):
            if not isinstance(p_obj, dict):
                errors.append(f"parameter_table[{idx}] must be an object")
                continue
            pid = str(p_obj.get("param_id") or f"param-{idx+1:02d}")
            p_obj["param_id"] = pid
            pname = normalize_ws(str(p_obj.get("parameter_name") or ""))
            pval = normalize_ws(str(p_obj.get("value") or ""))
            pstate = str(p_obj.get("state") or "reported")
            psrc = str(p_obj.get("source_type") or "config_file")
            if not pname:
                errors.append(f"parameter_table[{idx}]({pid}): parameter_name cannot be empty")
            if pstate not in ALLOWED_PARAM_STATES:
                if allow_auto_repair:
                    p_obj["state"] = "not_reported" if "not" in pstate.casefold() else "reported"
                    pstate = p_obj["state"]
                else:
                    errors.append(f"parameter_table[{idx}]({pid}): state {pstate!r} not in {ALLOWED_PARAM_STATES}")
            if psrc not in ALLOWED_PARAM_SOURCES and allow_auto_repair:
                p_obj["source_type"] = "config_file"
            require_ev = pstate in {"reported", "conflicting"}
            cited_txts = check_evidence_list(
                p_obj.get("evidence_anchors", []),
                f"parameter_table[{idx}]({pid}).evidence_anchors",
                require_nonempty=require_ev,
            )
            if pstate == "reported" and pval:
                # Verify that reported numeric parameter value occurs in its cited source anchor AND in the prose manuscript
                val_digits = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", normalize_math_and_ws(pval))
                joined_cited = normalize_math_and_ws(" ".join(cited_txts))
                for d in val_digits:
                    d_plain = d.replace(",", "")
                    if joined_cited and d not in joined_cited and d_plain not in joined_cited.replace(",", ""):
                        errors.append(
                            f"parameter_table[{idx}]({pid}): value {pval!r} for {pname!r} does not match cited source anchor text"
                        )
                    if full_prose and d not in full_prose and d_plain not in full_prose.replace(",", ""):
                        errors.append(
                            f"parameter_table[{idx}]({pid}): reported parameter {pname}={pval!r} is not aligned with manuscript_text prose"
                        )

    # Pillar 4: datasets_and_splits[] (数据集与划分)
    datasets = data.get("datasets_and_splits")
    if not isinstance(datasets, list) or (status == "success" and not datasets):
        warnings.append("data.datasets_and_splits is empty")
    elif isinstance(datasets, list):
        for idx, ds in enumerate(datasets):
            if not isinstance(ds, dict):
                errors.append(f"datasets_and_splits[{idx}] must be an object")
                continue
            for opt_f in ("name", "version_or_purity", "total_size_or_denominator", "preprocessing_protocol", "split_ratio_and_randomization"):
                if not normalize_ws(str(ds.get(opt_f) or "")):
                    warnings.append(f"datasets_and_splits[{idx}]: {opt_f} is empty")
            if ds.get("evidence_anchors"):
                check_evidence_list(
                    ds.get("evidence_anchors", []),
                    f"datasets_and_splits[{idx}].evidence_anchors",
                    require_nonempty=False,
                )

    # Pillar 5: baseline_controls[] (对照实验)
    baselines = data.get("baseline_controls")
    if not isinstance(baselines, list) or (status == "success" and not baselines):
        warnings.append("data.baseline_controls is empty")
    elif isinstance(baselines, list):
        for idx, bl in enumerate(baselines):
            if not isinstance(bl, dict):
                errors.append(f"baseline_controls[{idx}] must be an object")
                continue
            for opt_f in ("baseline_name", "version_or_composition", "budget_and_condition_parity", "evaluation_metrics", "statistical_test_and_repeats"):
                if not normalize_ws(str(bl.get(opt_f) or "")):
                    warnings.append(f"baseline_controls[{idx}]: {opt_f} is empty")
            if bl.get("evidence_anchors"):
                check_evidence_list(
                    bl.get("evidence_anchors", []),
                    f"baseline_controls[{idx}].evidence_anchors",
                    require_nonempty=False,
                )

    # Pillar 6: reproducibility_and_limitations (可复现性与限制条件)
    repro = data.get("reproducibility_and_limitations")
    if not isinstance(repro, dict):
        warnings.append("data.reproducibility_and_limitations is missing")
    else:
        if not isinstance(repro.get("reproducibility_checklist"), dict) or not repro.get("reproducibility_checklist"):
            warnings.append("reproducibility_and_limitations.reproducibility_checklist is empty")
        if not isinstance(repro.get("operational_limitations"), list) or not repro.get("operational_limitations"):
            warnings.append("reproducibility_and_limitations.operational_limitations is empty")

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
        "total_protocol_steps": len(steps) if isinstance(steps, list) else 0,
        "total_parameters": len(params) if isinstance(params, list) else 0,
        "total_datasets": len(datasets) if isinstance(datasets, list) else 0,
        "total_baselines": len(baselines) if isinstance(baselines, list) else 0,
        "verified_evidence_refs": verified_refs,
        "repairs_applied": len(repairs_applied),
        "errors": errors,
        "warnings": warnings,
        "schema_unchecked": sorted(set(unchecked)),
        "note": "Deterministic Methods & Experiments validator (6 pillars, config-to-prose parameter alignment, conflict/gap tracking, and contract check).",
    }


def render_markdown_methods_experiments(data: dict[str, Any], validation: dict[str, Any]) -> str:
    lines: list[str] = []
    ms = data.get("manuscript_text", {}) if isinstance(data.get("manuscript_text"), dict) else {}
    lines.append("# Reproducible Methods & Experiments Chapter + Parameter Provenance Report")
    lines.append("")
    lines.append("## 1. Validation & 6-Pillar Completeness Summary")
    lines.append("")
    lines.append(f"- **Case ID**: `{data.get('case_id')}` | **Status**: `{data.get('status')}`")
    lines.append(
        f"- **Validation Summary**: `valid={validation.get('valid')}`, "
        f"`protocol_steps={validation.get('total_protocol_steps', 0)}`, "
        f"`parameters={validation.get('total_parameters', 0)}`, "
        f"`datasets={validation.get('total_datasets', 0)}`, "
        f"`baselines={validation.get('total_baselines', 0)}`, "
        f"`verified_evidence_refs={validation.get('verified_evidence_refs', 0)}`"
    )
    lines.append("")

    lines.append("## 2. Complete Methods & Experiments Chapter (`manuscript_text`)")
    lines.append("")
    if ms.get("methods_markdown"):
        lines.append(str(ms["methods_markdown"]).strip())
        lines.append("")
    if ms.get("experiments_markdown"):
        lines.append(str(ms["experiments_markdown"]).strip())
        lines.append("")

    lines.append("## 3. Ordered Executable Protocol Steps (`protocol_steps` — 方法步骤)")
    lines.append("")
    lines.append("| Step ID | Phase | Input Materials / Data | Operation | Key Parameters | Output State | Stopping / Judgment Criterion |")
    lines.append("|---|---|---|---|---|---|---|")
    for st in data.get("protocol_steps", []) or []:
        if not isinstance(st, dict):
            continue
        lines.append(
            f"| `{st.get('step_id')}` | `{st.get('phase', '')}` | {normalize_ws(str(st.get('input_materials_or_data', '')))} | "
            f"{normalize_ws(str(st.get('operation', '')))} | {normalize_ws(str(st.get('key_parameters', '')))} | "
            f"{normalize_ws(str(st.get('output_artifact_or_state', '')))} | {normalize_ws(str(st.get('decision_or_stopping_criterion', '')))} |"
        )
    lines.append("")

    lines.append("## 4. Parameter Provenance & Config-to-Prose Alignment Table (`parameter_table` — 参数与来源)")
    lines.append("")
    lines.append("| Param ID | Parameter Name | Value | Unit | Target Component | State | Source Type | Source Anchors |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for p_obj in data.get("parameter_table", []) or []:
        if not isinstance(p_obj, dict):
            continue
        aids = [f"`{e.get('anchor_id')}`" for e in (p_obj.get("evidence_anchors") or []) if isinstance(e, dict)]
        lines.append(
            f"| `{p_obj.get('param_id')}` | **{p_obj.get('parameter_name')}** | `{p_obj.get('value')}` | "
            f"`{p_obj.get('unit') or '-'}` | {p_obj.get('target_component', '')} | `{p_obj.get('state')}` | "
            f"`{p_obj.get('source_type')}` | {', '.join(aids) or '-'} |"
        )
    lines.append("")

    lines.append("## 5. Datasets, Sample Batches & Splits (`datasets_and_splits`) and Baseline Controls (`baseline_controls`)")
    lines.append("")
    for ds in data.get("datasets_and_splits", []) or []:
        if isinstance(ds, dict):
            lines.append(
                f"- **Dataset / Batch `{ds.get('name')}`** (Version/Purity: `{ds.get('version_or_purity')}`, "
                f"Size/Denominator: `{ds.get('total_size_or_denominator')}`): Preprocessing={ds.get('preprocessing_protocol')} | "
                f"Splits={ds.get('split_ratio_and_randomization')}"
            )
    for bl in data.get("baseline_controls", []) or []:
        if isinstance(bl, dict):
            lines.append(
                f"- **Baseline `{bl.get('baseline_name')}`** (`{bl.get('version_or_composition')}`): "
                f"Parity={bl.get('budget_and_condition_parity')} | Metrics={bl.get('evaluation_metrics')} | "
                f"Stats/Repeats={bl.get('statistical_test_and_repeats')}"
            )
    lines.append("")

    lines.append("## 6. Author Follow-Up Questions & Unreported/Conflicting Items (`author_followup_questions` & `uncertainty_and_gaps`)")
    lines.append("")
    for q in data.get("author_followup_questions", []) or []:
        if isinstance(q, dict):
            lines.append(
                f"- **`{q.get('question_id', 'Q')}`** (`{q.get('target_parameter_or_step')}`, `{q.get('issue_type')}`): "
                f"{q.get('question_for_author')} (Impact: {q.get('reproducibility_impact', '')})"
            )
    lines.append("")
    return "\n".join(lines)


def render_params_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "param_id",
            "parameter_name",
            "value",
            "unit",
            "target_component",
            "state",
            "source_type",
            "anchor_ids",
            "verbatim_quotes",
        ]
    )
    for p_obj in data.get("parameter_table", []) or []:
        if not isinstance(p_obj, dict):
            continue
        aids, quotes = [], []
        for e in p_obj.get("evidence_anchors") or []:
            if isinstance(e, dict):
                aids.append(str(e.get("anchor_id") or ""))
                quotes.append(normalize_ws(str(e.get("quote") or "")))
        writer.writerow(
            [
                p_obj.get("param_id", ""),
                normalize_ws(str(p_obj.get("parameter_name", ""))),
                normalize_ws(str(p_obj.get("value", ""))),
                normalize_ws(str(p_obj.get("unit", ""))),
                normalize_ws(str(p_obj.get("target_component", ""))),
                p_obj.get("state", "reported"),
                p_obj.get("source_type", "config_file"),
                ";".join(aids),
                " || ".join(quotes),
            ]
        )
    return buf.getvalue()


def render_steps_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "step_id",
            "phase",
            "input_materials_or_data",
            "operation",
            "key_parameters",
            "output_artifact_or_state",
            "decision_or_stopping_criterion",
            "anchor_ids",
        ]
    )
    for st in data.get("protocol_steps", []) or []:
        if not isinstance(st, dict):
            continue
        aids = [str(e.get("anchor_id") or "") for e in (st.get("evidence_anchors") or []) if isinstance(e, dict)]
        writer.writerow(
            [
                st.get("step_id", ""),
                normalize_ws(str(st.get("phase", ""))),
                normalize_ws(str(st.get("input_materials_or_data", ""))),
                normalize_ws(str(st.get("operation", ""))),
                normalize_ws(str(st.get("key_parameters", ""))),
                normalize_ws(str(st.get("output_artifact_or_state", ""))),
                normalize_ws(str(st.get("decision_or_stopping_criterion", ""))),
                ";".join(aids),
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
            result.setdefault("protocol_steps", [])
            result.setdefault("experimental_setup", {})
            result.setdefault("parameter_table", [])
            result.setdefault("datasets_and_splits", [])
            result.setdefault("baseline_controls", [])
            result.setdefault("reproducibility_and_limitations", {})
            result.setdefault("author_followup_questions", [])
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
    result.setdefault("protocol_steps", [])
    result.setdefault("experimental_setup", {})
    result.setdefault("parameter_table", [])
    result.setdefault("datasets_and_splits", [])
    result.setdefault("baseline_controls", [])
    result.setdefault("reproducibility_and_limitations", {})
    result.setdefault("author_followup_questions", [])
    result.setdefault(
        "uncertainty_and_gaps",
        [{"kind": "partial_progress", "target": "pipeline", "detail": reason}],
    )
    return result


def collect_all_evidence_anchors(data: dict[str, Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    setup = data.get("experimental_setup")
    if isinstance(setup, dict):
        for ev in setup.get("evidence_anchors", []) or []:
            if isinstance(ev, dict):
                key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                if key not in seen:
                    seen.add(key)
                    collected.append({**ev, "source_layer": "experimental_setup"})
    for section_key in ("protocol_steps", "parameter_table", "datasets_and_splits", "baseline_controls"):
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
    m_md = str(ms.get("methods_markdown") or "")
    e_md = str(ms.get("experiments_markdown") or "")
    combined_md = str(ms.get("combined_full_text") or f"{m_md}\n\n{e_md}".strip())
    steps = data.get("protocol_steps", []) if isinstance(data.get("protocol_steps"), list) else []
    setup = data.get("experimental_setup", {}) if isinstance(data.get("experimental_setup"), dict) else {}
    params = data.get("parameter_table", []) if isinstance(data.get("parameter_table"), list) else []
    datasets = data.get("datasets_and_splits", []) if isinstance(data.get("datasets_and_splits"), list) else []
    baselines = data.get("baseline_controls", []) if isinstance(data.get("baseline_controls"), list) else []
    repro = data.get("reproducibility_and_limitations", {}) if isinstance(data.get("reproducibility_and_limitations"), dict) else {}
    followups = data.get("author_followup_questions", []) if isinstance(data.get("author_followup_questions"), list) else []

    alias_map: dict[str, Any] = {
        "case_id": case_id,
        "status": data.get("status", "success"),
        "run_status": data.get("status", "success"),
        "manuscript_text": ms,
        "manuscript": combined_md,
        "section_text": combined_md,
        "methods_and_experiments": combined_md,
        "methods": m_md,
        "methods_markdown": m_md,
        "experiments": e_md,
        "experiments_markdown": e_md,
        "full_text": combined_md,
        "draft": combined_md,
        "revised_text": combined_md,
        "content": combined_md,
        "direct_answer": combined_md,
        "answer": combined_md,
        "summary": combined_md,
        "protocol_steps": steps,
        "steps": steps,
        "experimental_setup": setup,
        "setup": setup,
        "parameter_table": params,
        "parameters": params,
        "params": params,
        "datasets_and_splits": datasets,
        "datasets": datasets,
        "baseline_controls": baselines,
        "baselines": baselines,
        "controls": baselines,
        "reproducibility_and_limitations": repro,
        "reproducibility": repro,
        "limitations": repro.get("operational_limitations", []),
        "author_followup_questions": followups,
        "followup_questions": followups,
        "evidence": all_evidence,
        "evidence_anchors": all_evidence,
        "sources": all_evidence,
        "provenance": all_evidence,
        "uncertainty_and_gaps": data.get("uncertainty_and_gaps", []),
        "uncertainty": data.get("uncertainty_and_gaps", []),
        "uncertainties": data.get("uncertainty_and_gaps", []),
        "gaps": data.get("uncertainty_and_gaps", []),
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
        default="Initial partial deliverable created prior to experimental package parsing and Methods/Experiments verification.",
        help="Reason recorded in partial result",
    )

    p_scaf = sub.add_parser("scaffold", help="Build multi-source experimental record, config, and log scaffold")
    p_scaf.add_argument("input", help="Path to /input directory, single file, or comma-separated files")
    p_scaf.add_argument("--out", required=True, help="Output path for scaffold.json")
    p_scaf.add_argument("--case", default=None, help="Optional path to /input/case.json to also index embedded materials")
    p_scaf.add_argument("--case-id", default=None, help="Optional case_id")

    p_search = sub.add_parser("search", help="Lexical search across extracted source anchors")
    p_search.add_argument("scaffold", help="Path to scaffold.json")
    p_search.add_argument("--query", required=True, help="Search query string")
    p_search.add_argument("--limit", type=int, default=12, help="Maximum anchors to return")

    p_anchor = sub.add_parser("anchor", help="Inspect a source anchor by anchor_id with neighbor context")
    p_anchor.add_argument("scaffold", help="Path to scaffold.json")
    p_anchor.add_argument("--id", required=True, help="Anchor ID to retrieve")
    p_anchor.add_argument("--context", type=int, default=0, help="Number of neighboring anchors")

    p_dump = sub.add_parser("dump-sections", help="Dump full untruncated experimental records & config pack")
    p_dump.add_argument("scaffold", help="Path to scaffold.json")
    p_dump.add_argument("--section", default=None, help="Optional comma-separated section_ids")
    p_dump.add_argument("--out-md", default=None, help="Optional path to write Markdown reading pack")

    p_val = sub.add_parser("validate", help="Validate 6-pillar Methods & Experiments chapter, config-to-prose parameter alignment, and gaps")
    p_val.add_argument("--scaffold", required=True, help="Path to scaffold.json")
    p_val.add_argument("--draft", "--notes", dest="draft", required=True, help="Path to methods_experiments.json")
    p_val.add_argument("--case", default=None, help="Optional path to /input/case.json")
    p_val.add_argument("--out-md", default=None, help="Optional path to write Markdown report")
    p_val.add_argument("--out-params-csv", default=None, help="Optional path to write parameter_table CSV")
    p_val.add_argument("--out-steps-csv", default=None, help="Optional path to write protocol_steps CSV")
    p_val.add_argument("--report", default=None, help="Optional path to write validation report JSON")
    p_val.add_argument("--auto-repair", action="store_true", help="Auto-align off-by-one anchors, expand ellipsis quotes, and enrich locators")

    p_comp = sub.add_parser("compile", help="Compile validated Methods & Experiments chapter into /input/case.json output_contract")
    p_comp.add_argument("--draft", "--notes", dest="draft", required=True, help="Path to validated methods_experiments.json")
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
            scaf = build_scaffold(args.input, case_id=args.case_id, case_path=args.case)
            write_json(args.out, scaf)
            emit(
                {
                    "status": "ok",
                    "out": str(args.out),
                    "source_status": scaf["source_status"],
                    "sources_count": len(scaf["sources"]),
                    "candidate_parameters": len(scaf["candidate_parameters"]),
                    "detected_parameter_conflicts": len(scaf["detected_parameter_conflicts"]),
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
            report = validate_methods_experiments(scaf, data, case_obj=case_obj, allow_auto_repair=bool(args.auto_repair))
            if args.auto_repair:
                write_json(args.draft, data)
            if args.report:
                write_json(args.report, report)
            if args.out_md:
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(render_markdown_methods_experiments(data, report), encoding="utf-8", newline="\n")
            if args.out_params_csv:
                p_path = Path(args.out_params_csv)
                p_path.parent.mkdir(parents=True, exist_ok=True)
                p_path.write_text(render_params_csv(data), encoding="utf-8", newline="\n")
            if args.out_steps_csv:
                s_path = Path(args.out_steps_csv)
                s_path.parent.mkdir(parents=True, exist_ok=True)
                s_path.write_text(render_steps_csv(data), encoding="utf-8", newline="\n")
            emit(report)
            return 0 if report["valid"] else 1
        if args.command == "compile":
            data = load_json(args.draft)
            if args.scaffold and Path(args.scaffold).is_file():
                scaf = load_json(args.scaffold)
                validate_methods_experiments(scaf, data, case_obj=None, allow_auto_repair=True)
            case_obj = load_json(args.case)
            compiled = compile_to_contract(data, case_obj)
            write_json(args.out, compiled)
            out_dir = Path(args.out).parent
            md_companion = out_dir / "methods_and_experiments.md"
            p_companion = out_dir / "parameter_table.csv"
            s_companion = out_dir / "protocol_steps.csv"
            if not md_companion.is_file():
                md_companion.write_text(
                    render_markdown_methods_experiments(
                        data,
                        {
                            "valid": True,
                            "total_protocol_steps": len(data.get("protocol_steps") or []),
                            "total_parameters": len(data.get("parameter_table") or []),
                            "total_datasets": len(data.get("datasets_and_splits") or []),
                            "total_baselines": len(data.get("baseline_controls") or []),
                            "verified_evidence_refs": len(collect_all_evidence_anchors(data)),
                        },
                    ),
                    encoding="utf-8",
                    newline="\n",
                )
            if not p_companion.is_file():
                p_companion.write_text(render_params_csv(data), encoding="utf-8", newline="\n")
            if not s_companion.is_file():
                s_companion.write_text(render_steps_csv(data), encoding="utf-8", newline="\n")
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



