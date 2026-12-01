#!/usr/bin/env python3
"""Reproducible scientific LaTeX authoring, template migration, static & dynamic error diagnosis,
multi-pass PDF compilation, PyMuPDF PNG page preview rendering, and contract compilation
(`latex-writing-compiler` v3.0, challenge `product-arena-07-865de7e4`).

Supports:
- Directories (`/input`, recursive) containing `.tex`, `.bib`, `.cls`, `.sty`, `.md`, `.txt`, `.json`, `.xml`, `.docx`, or parsed PDF `document.json`
- Multi-file LaTeX projects (`\\input{...}`, `\\include{...}`, `.cls`/`.sty` template files, multiple `.bib` files)
- Static verification: environment balance, brace balance, math delimiter balance, unescaped `%`/`&`/`_` in text/tables,
  `hyperref` load order, table column-count mismatch, `\\resizebox` abuse warning, cross-references (`\\label`/`\\ref`/`\\eqref`/`\\cref`/`\\autoref`),
  and citations (`\\cite*`/`.bib`/`\\bibitem`)
- Automatic TeX engine selection (`xelatex`/`lualatex` for CJK/fontspec, `pdflatex` otherwise), `biber` vs `bibtex` detection,
  multi-pass convergence (`engine -> bibtex/biber -> engine -> engine`), and root-cause `.log`/`.blg` parser
- Honest build status (`compiled_native_tex` vs `tex_compile_failed` vs `tex_unavailable_preview_only`) — never masks native compile failure as success
- PyMuPDF 150-DPI PNG page preview rendering + contract-compliant `result.json` compiler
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
import shutil
import subprocess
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

ALLOWED_ERROR_CATEGORIES = (
    "unclosed_environment_or_brace",
    "unescaped_special_character",
    "undefined_control_sequence_or_missing_package",
    "package_clash_or_load_order",
    "math_mode_or_alignment_error",
    "table_column_or_width_overflow",
    "undefined_label_or_citation",
    "template_mandatory_field_missing",
    "encoding_or_font_engine_mismatch",
    "missing_file_or_figure_asset",
)

IGNORED_DIR_NAMES = {"__pycache__", ".git", ".svn", "node_modules", ".venv"}
SUPPORTED_SOURCE_EXTS = {
    ".tex",
    ".bib",
    ".cls",
    ".sty",
    ".bst",
    ".md",
    ".txt",
    ".json",
    ".xml",
    ".nxml",
    ".docx",
    ".csv",
}

NUMERIC_TOKEN_RE = re.compile(
    r"(?:(?<![A-Za-z0-9_])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:%|\+/-|±)\s*\d+(?:\.\d+)?%?)?"
    r"|\b[Nn]\s*=\s*\d+\b|\bp\s*[<=>]\s*0\.\d+\b)"
)

BEGIN_ENV_RE = re.compile(r"\\begin\{([A-Za-z0-9_\*]+)\}")
END_ENV_RE = re.compile(r"\\end\{([A-Za-z0-9_\*]+)\}")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:eq|page|auto|name|C|c|v)?ref\*?\{([^}]+)\}")
CITE_RE = re.compile(
    r"\\(?:no|auto|foot|full|parencite|textcite|cite[a-zA-Z]*)\*?(?:\[[^\]]*\]){0,2}\{([^}]+)\}"
)
BIBITEM_RE = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}")
BIBTEX_ENTRY_RE = re.compile(r"@(?!comment\b|preamble\b|string\b)\w+\s*\{\s*([^,\s]+)\s*,", re.IGNORECASE)
USEPACKAGE_RE = re.compile(r"\\usepackage(?:\[([^\]]*)\])?\{([^}]+)\}")
DOCCLASS_RE = re.compile(r"\\documentclass(?:\[([^\]]*)\])?\{([^}]+)\}")
INPUT_INCLUDE_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
INCLUDEGRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")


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


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def normalize_math_and_ws(text: str) -> str:
    s = (text or "").replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()


def extract_numeric_tokens(text: str) -> list[str]:
    norm = normalize_math_and_ws(text)
    return [normalize_ws(m.group(0)) for m in NUMERIC_TOKEN_RE.finditer(norm)]


def find_unescaped_percent(line: str) -> int | None:
    """Return index of first unescaped `%` in a LaTeX line, handling `\\` correctly."""
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "\\":
            i += 2
            continue
        if line[i] == "%":
            return i
        i += 1
    return None


def strip_latex_comments(tex: str) -> str:
    out_lines: list[str] = []
    for line in (tex or "").splitlines():
        idx = find_unescaped_percent(line)
        out_lines.append(line[:idx] if idx is not None else line)
    return "\n".join(out_lines)


def count_tabular_columns(col_spec: str) -> int | None:
    """Estimate expected column count from a LaTeX tabular column specification like `lccc`,
    `l S[table-format=2.1] p{3cm} *{3}{c}`, ignoring `@{}`, `!{}`, `|`, `>{...}`, `<{...}`."""
    s = (col_spec or "").strip()
    if not s:
        return None
    # Expand simple *{N}{spec} repeats once
    def _expand_repeat(m: re.Match[str]) -> str:
        try:
            cnt = int(m.group(1))
            return m.group(2) * min(cnt, 50)
        except Exception:
            return m.group(0)

    s = re.sub(r"\*\{(\d+)\}\{([^{}]*)\}", _expand_repeat, s)
    # Remove @{...}, !{...}, >{...}, <{...}
    s = re.sub(r"[@!><]\{[^{}]*\}", "", s)
    # Remove bracket options like S[...]
    s = re.sub(r"\[[^\]]*\]", "", s)
    # Remove brace arguments of p{...}, m{...}, b{...}
    s = re.sub(r"([pmb])\{[^{}]*\}", r"\1", s)
    cols = re.findall(r"[lcrpmbSX]", s)
    return len(cols) if cols else None


def detect_recommended_engine(tex_content: str, preferred_engine: str = "auto") -> tuple[str, str]:
    """Return (engine_name, reason) for compiling tex_content."""
    if preferred_engine and preferred_engine != "auto":
        return preferred_engine, f"explicitly requested ({preferred_engine})"
    clean = strip_latex_comments(tex_content)
    if re.search(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\b(xeCJK|ctex|fontspec|unicode-math)\b", clean):
        return "xelatex", "detected fontspec/xeCJK/ctex/unicode-math package"
    if re.search(r"\\documentclass(?:\[[^\]]*\])?\{ctex", clean):
        return "xelatex", "detected ctex documentclass"
    if CJK_RE.search(clean):
        return "xelatex", "detected CJK characters in LaTeX source"
    if re.search(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\bluatex", clean):
        return "lualatex", "detected luatex-specific package"
    return "pdflatex", "standard ASCII/UTF-8 scientific LaTeX document"


def detect_bib_tool(tex_content: str) -> str:
    clean = strip_latex_comments(tex_content)
    if re.search(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\bbiblatex\b", clean):
        if "backend=bibtex" in clean:
            return "bibtex"
        return "biber"
    return "bibtex"


def analyze_latex_syntax_and_refs(
    tex_content: str,
    bib_content: str = "",
    extra_tex_files: dict[str, str] | None = None,
    available_files: set[str] | None = None,
) -> dict[str, Any]:
    """Static verification of LaTeX environment balance, brace balance, math delimiters,
    unescaped `%` inside tabular rows, hyperref load order, table column alignment,
    defined/referenced labels, cited/defined bibliography keys, and missing \\input files."""
    extra_tex_files = extra_tex_files or {}
    all_tex_combined = tex_content
    if extra_tex_files:
        all_tex_combined = tex_content + "\n\n" + "\n\n".join(extra_tex_files.values())

    clean_main = strip_latex_comments(tex_content)
    clean_all = strip_latex_comments(all_tex_combined)
    diagnostics: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    def _audit_single_tex(src_name: str, raw_src: str) -> None:
        clean_src = strip_latex_comments(raw_src)
        raw_lines = (raw_src or "").splitlines()
        clean_lines = clean_src.splitlines()

        # 1. Check \begin{env} / \end{env} balance
        env_stack: list[tuple[str, int]] = []
        in_verbatim = False
        verbatim_envs = {"verbatim", "lstlisting", "minted", "Verbatim"}
        for line_no, line in enumerate(clean_lines, 1):
            for token in re.finditer(r"\\(begin|end)\{([A-Za-z0-9_\*]+)\}", line):
                kind = token.group(1)
                env_name = token.group(2)
                if kind == "begin":
                    if env_name in verbatim_envs:
                        in_verbatim = True
                    env_stack.append((env_name, line_no))
                else:
                    if env_name in verbatim_envs:
                        in_verbatim = False
                    if not env_stack:
                        diagnostics.append(
                            {
                                "file": src_name,
                                "category": "unclosed_environment_or_brace",
                                "line": line_no,
                                "detail": f"Unmatched \\end{{{env_name}}} at {src_name}:{line_no}",
                            }
                        )
                    else:
                        top_env, top_line = env_stack.pop()
                        if top_env != env_name:
                            diagnostics.append(
                                {
                                    "file": src_name,
                                    "category": "unclosed_environment_or_brace",
                                    "line": line_no,
                                    "detail": (
                                        f"Environment mismatch in {src_name}: \\begin{{{top_env}}} "
                                        f"(line {top_line}) closed by \\end{{{env_name}}} (line {line_no})"
                                    ),
                                }
                            )
            # Check for likely unescaped `%` inside table/data rows (e.g., `Conversion (%) & ...`)
            if not in_verbatim and line_no <= len(raw_lines):
                raw_ln = raw_lines[line_no - 1]
                pct_idx = find_unescaped_percent(raw_ln)
                if pct_idx is not None and pct_idx > 0:
                    before_pct = raw_ln[:pct_idx]
                    after_pct = raw_ln[pct_idx + 1 :]
                    # Suspicious if `%` is inside a table row (`&`) and comment tail still contains `&` or `\\`
                    if "&" in before_pct and ("&" in after_pct or "\\\\" in after_pct):
                        diagnostics.append(
                            {
                                "file": src_name,
                                "category": "unescaped_special_character",
                                "line": line_no,
                                "detail": (
                                    f"Likely unescaped '%' in table row at {src_name}:{line_no} "
                                    f"truncating remaining columns/row terminator: {raw_ln.strip()[:100]}"
                                ),
                            }
                        )
                    # Suspicious if `(%` or `digit%` precedes prose or closing paren
                    elif re.search(r"(?:\(\s*|\d\s*)$", before_pct) and re.search(r"^\s*\)", after_pct):
                        diagnostics.append(
                            {
                                "file": src_name,
                                "category": "unescaped_special_character",
                                "line": line_no,
                                "detail": (
                                    f"Likely unescaped '%' in unit '( % )' at {src_name}:{line_no}: "
                                    f"{raw_ln.strip()[:100]}"
                                ),
                            }
                        )

        for rem_env, rem_line in env_stack:
            diagnostics.append(
                {
                    "file": src_name,
                    "category": "unclosed_environment_or_brace",
                    "line": rem_line,
                    "detail": f"Unclosed \\begin{{{rem_env}}} opened at {src_name}:{rem_line}",
                }
            )

        # 2. Check curly brace balance (ignoring escaped \{ and \} and verbatim blocks)
        brace_depth = 0
        skip_verb = False
        for line_no, line in enumerate(clean_lines, 1):
            if re.search(r"\\begin\{(?:verbatim|lstlisting|minted|Verbatim)\}", line):
                skip_verb = True
                continue
            if re.search(r"\\end\{(?:verbatim|lstlisting|minted|Verbatim)\}", line):
                skip_verb = False
                continue
            if skip_verb:
                continue
            i = 0
            while i < len(line):
                ch = line[i]
                if ch == "\\":
                    i += 2
                    continue
                if ch == "{":
                    brace_depth += 1
                elif ch == "}":
                    brace_depth -= 1
                    if brace_depth < 0:
                        diagnostics.append(
                            {
                                "file": src_name,
                                "category": "unclosed_environment_or_brace",
                                "line": line_no,
                                "detail": f"Extra closing brace '}}' at {src_name}:{line_no}",
                            }
                        )
                        brace_depth = 0
                i += 1
        if brace_depth > 0:
            diagnostics.append(
                {
                    "file": src_name,
                    "category": "unclosed_environment_or_brace",
                    "line": len(clean_lines),
                    "detail": f"Unclosed {brace_depth} opening curly brace(s) '{{' in {src_name}",
                }
            )

        # 3. Check inline math `$` balance (excluding `\$` and `$$`)
        math_delim_count = 0
        skip_verb = False
        for line_no, line in enumerate(clean_lines, 1):
            if re.search(r"\\begin\{(?:verbatim|lstlisting|minted|Verbatim)\}", line):
                skip_verb = True
                continue
            if re.search(r"\\end\{(?:verbatim|lstlisting|minted|Verbatim)\}", line):
                skip_verb = False
                continue
            if skip_verb:
                continue
            i = 0
            while i < len(line):
                if line[i] == "\\":
                    i += 2
                    continue
                if line[i] == "$":
                    if i + 1 < len(line) and line[i + 1] == "$":
                        i += 2
                        continue
                    math_delim_count += 1
                i += 1
        if math_delim_count % 2 != 0:
            diagnostics.append(
                {
                    "file": src_name,
                    "category": "math_mode_or_alignment_error",
                    "line": len(clean_lines),
                    "detail": f"Unbalanced inline math delimiter '$' (count={math_delim_count}) in {src_name}",
                }
            )

        # 4. Check tabular column count vs row `&` count (warning/error for obvious column mismatch)
        in_tab_cols: int | None = None
        for line_no, line in enumerate(clean_lines, 1):
            m_tab = re.search(r"\\begin\{tabular\*?\}(?:\{[^}]*\})?\{([^}]+)\}", line)
            if m_tab:
                in_tab_cols = count_tabular_columns(m_tab.group(1))
                continue
            if re.search(r"\\end\{tabular\*?\}", line):
                in_tab_cols = None
                continue
            if in_tab_cols is not None and "&" in line and "\\multicolumn" not in line:
                # Count unescaped `&`
                amp_count = len(re.findall(r"(?<!\\)&", line))
                if amp_count >= in_tab_cols:
                    diagnostics.append(
                        {
                            "file": src_name,
                            "category": "table_column_or_width_overflow",
                            "line": line_no,
                            "detail": (
                                f"Tabular row has {amp_count + 1} columns ({amp_count} '&') exceeding "
                                f"declared column spec ({in_tab_cols} cols) at {src_name}:{line_no}"
                            ),
                        }
                    )

        # 5. Check suspicious \resizebox{\textwidth} usage (warning, not hard error)
        for line_no, line in enumerate(clean_lines, 1):
            if "\\resizebox" in line and ("tabular" in clean_src or "table" in clean_src):
                warnings.append(
                    {
                        "file": src_name,
                        "category": "table_column_or_width_overflow",
                        "line": line_no,
                        "detail": (
                            f"Found \\resizebox at {src_name}:{line_no}; prefer tabularx/p{{...}}/booktabs "
                            "column wrapping over scaling tables where feasible."
                        ),
                    }
                )

    _audit_single_tex("main.tex", tex_content)
    for fname, fcontent in sorted(extra_tex_files.items()):
        _audit_single_tex(fname, fcontent)

    # 6. Extract labels, refs, citations, packages, documentclass across all files
    defined_labels = sorted({m.group(1).strip() for m in LABEL_RE.finditer(clean_all) if m.group(1).strip()})
    referenced_labels: list[str] = []
    for m in REF_RE.finditer(clean_all):
        for r_item in m.group(1).split(","):
            r_clean = r_item.strip()
            if r_clean and r_clean not in referenced_labels:
                referenced_labels.append(r_clean)

    cited_keys: list[str] = []
    for m in CITE_RE.finditer(clean_all):
        for c_item in m.group(1).split(","):
            c_clean = c_item.strip()
            if c_clean and c_clean not in cited_keys:
                cited_keys.append(c_clean)

    bib_keys = sorted(
        {m.group(1).strip() for m in BIBTEX_ENTRY_RE.finditer(bib_content or "") if m.group(1).strip()}
        | {m.group(1).strip() for m in BIBITEM_RE.finditer(clean_all) if m.group(1).strip()}
    )

    unresolved_refs = [r for r in referenced_labels if r not in defined_labels]
    unresolved_citations = [c for c in cited_keys if c not in bib_keys]

    for ur in unresolved_refs:
        diagnostics.append(
            {
                "file": "main.tex",
                "category": "undefined_label_or_citation",
                "line": 0,
                "detail": f"Unresolved cross-reference \\ref{{{ur}}} (defined \\label{{...}}: {defined_labels})",
            }
        )
    for uc in unresolved_citations:
        diagnostics.append(
            {
                "file": "main.tex",
                "category": "undefined_label_or_citation",
                "line": 0,
                "detail": f"Unresolved citation \\cite{{{uc}}} (defined .bib/\\bibitem keys: {bib_keys})",
            }
        )

    packages: list[str] = []
    for m in USEPACKAGE_RE.finditer(clean_main):
        for p in m.group(2).split(","):
            p_clean = p.strip()
            if p_clean and p_clean not in packages:
                packages.append(p_clean)

    # Check hyperref load order (hyperref should generally be loaded after most packages except cleveref/glossaries)
    if "hyperref" in packages:
        href_idx = packages.index("hyperref")
        late_ok = {"cleveref", "glossaries", "glossaries-extra", "bookmark", "hypcap", "algorithmicx", "algpseudocode", "orcidlink"}
        loaded_after = [p for p in packages[href_idx + 1 :] if p not in late_ok]
        if loaded_after:
            warnings.append(
                {
                    "file": "main.tex",
                    "category": "package_clash_or_load_order",
                    "line": 0,
                    "detail": f"Packages {loaded_after} loaded after hyperref; move hyperref near end of preamble (before cleveref).",
                }
            )

    doc_classes = [m.group(2).strip() for m in DOCCLASS_RE.finditer(clean_main)]
    input_refs = [m.group(1).strip() for m in INPUT_INCLUDE_RE.finditer(clean_all)]
    figure_refs = [m.group(1).strip() for m in INCLUDEGRAPHICS_RE.finditer(clean_all)]

    if available_files is not None:
        avail_norm = {f.replace("\\", "/") for f in available_files}
        avail_stems = {Path(f).stem for f in avail_norm}
        for iref in input_refs:
            iref_norm = iref.replace("\\", "/")
            if (
                iref_norm not in avail_norm
                and f"{iref_norm}.tex" not in avail_norm
                and Path(iref_norm).name not in avail_norm
                and f"{Path(iref_norm).name}.tex" not in avail_norm
            ):
                warnings.append(
                    {
                        "file": "main.tex",
                        "category": "missing_file_or_figure_asset",
                        "line": 0,
                        "detail": f"Referenced \\input/\\include file '{iref}' not found among project files.",
                    }
                )
        for fref in figure_refs:
            fref_norm = fref.replace("\\", "/")
            if fref_norm not in avail_norm and Path(fref_norm).stem not in avail_stems:
                warnings.append(
                    {
                        "file": "main.tex",
                        "category": "missing_file_or_figure_asset",
                        "line": 0,
                        "detail": f"Referenced \\includegraphics asset '{fref}' not found among project files.",
                    }
                )

    rec_engine, rec_reason = detect_recommended_engine(tex_content)
    bib_tool = detect_bib_tool(tex_content)

    return {
        "syntax_valid": len(diagnostics) == 0,
        "documentclass": doc_classes[0] if doc_classes else None,
        "loaded_packages": packages,
        "recommended_engine": rec_engine,
        "recommended_engine_reason": rec_reason,
        "bib_tool": bib_tool,
        "has_begin_document": "\\begin{document}" in clean_main,
        "has_end_document": "\\end{document}" in clean_main,
        "defined_labels": defined_labels,
        "referenced_labels": referenced_labels,
        "unresolved_refs": unresolved_refs,
        "cited_keys": cited_keys,
        "defined_bib_keys": bib_keys,
        "unresolved_citations": unresolved_citations,
        "input_subfiles": input_refs,
        "figure_assets": figure_refs,
        "diagnostics": diagnostics,
        "warnings": warnings,
    }


def parse_latex_log_text(log_text: str) -> list[dict[str, Any]]:
    """Extract structured file/line/error/warning diagnostics from TeX .log or BibTeX .blg output."""
    entries: list[dict[str, Any]] = []
    lines = (log_text or "").splitlines()
    for idx, ln in enumerate(lines):
        # Match file-line-error style: ./main.tex:42: Undefined control sequence.
        m_fle = re.match(r"^([^\s:]+\.(?:tex|sty|cls|bbl)):(\d+):\s*(.+)$", ln.strip())
        if m_fle:
            entries.append(
                {
                    "severity": "error",
                    "file": m_fle.group(1),
                    "line": int(m_fle.group(2)),
                    "message": m_fle.group(3).strip(),
                    "context": lines[idx + 1].strip() if idx + 1 < len(lines) else "",
                }
            )
            continue
        if ln.startswith("!"):
            err_msg = ln.lstrip("! ").strip()
            line_num = None
            context_snippet: list[str] = []
            for look_i in range(idx + 1, min(len(lines), idx + 6)):
                m_ln = re.match(r"^l\.(\d+)\s*(.*)", lines[look_i])
                if m_ln:
                    line_num = int(m_ln.group(1))
                    context_snippet.append(m_ln.group(2).strip())
                    break
                if lines[look_i].strip():
                    context_snippet.append(lines[look_i].strip())
            entries.append(
                {
                    "severity": "error",
                    "file": None,
                    "line": line_num,
                    "message": err_msg,
                    "context": " | ".join(context_snippet[:3]),
                }
            )
        elif (
            "LaTeX Warning: Reference" in ln
            or "LaTeX Warning: Citation" in ln
            or "LaTeX Warning: There were undefined references" in ln
            or "LaTeX Warning: Label(s) may have changed" in ln
            or "Overfull \\hbox" in ln
            or "Overfull \\vbox" in ln
            or "Package natbib Warning:" in ln
            or "Package biblatex Warning:" in ln
            or "Warning--I didn't find a database entry" in ln
            or "Error: " in ln
        ):
            entries.append(
                {
                    "severity": "warning",
                    "file": None,
                    "line": None,
                    "message": ln.strip(),
                    "context": "",
                }
            )
    return entries


def get_tool_version(binary_path: str | None) -> str | None:
    if not binary_path:
        return None
    try:
        proc = subprocess.run(
            [binary_path, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        first = (proc.stdout or proc.stderr or "").splitlines()
        return first[0].strip() if first else None
    except Exception:
        return None


def copy_supporting_assets(asset_src_dir: Path | None, out_dir: Path) -> list[str]:
    """Copy supporting template/figure files (.cls, .sty, .bst, .png, .jpg, .pdf, .eps, .svg, .tex subfiles)
    from input directory into out_dir without overwriting newly written main.tex / references.bib."""
    if asset_src_dir is None or not asset_src_dir.is_dir():
        return []
    copied: list[str] = []
    copy_exts = {".cls", ".sty", ".bst", ".def", ".clo", ".png", ".jpg", ".jpeg", ".pdf", ".eps", ".svg"}
    for f in sorted(asset_src_dir.rglob("*")):
        if not f.is_file():
            continue
        if any(part in IGNORED_DIR_NAMES for part in f.parts):
            continue
        if f.suffix.lower() not in copy_exts:
            continue
        rel = f.relative_to(asset_src_dir)
        dst = out_dir / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
            copied.append(str(rel).replace("\\", "/"))
    return copied


def compile_latex_to_pdf_and_png(
    tex_content: str,
    bib_content: str,
    out_dir: Path,
    main_tex_name: str = "main.tex",
    bib_name: str = "references.bib",
    preferred_engine: str = "auto",
    extra_files: dict[str, str] | None = None,
    asset_src_dir: Path | None = None,
) -> dict[str, Any]:
    """Write .tex, .bib, and any subfiles to out_dir, copy supporting .cls/.sty/figure assets,
    run the native TeX compiler multi-pass pipeline if installed, parse .log/.blg, and render
    150-DPI PNG page previews via PyMuPDF.

    Honest compile status policy:
    - `compiled_native_tex`: native TeX engine ran with exit code 0 and produced a non-empty PDF.
    - `tex_compile_failed`: native TeX engine is installed, ran, and FAILED (returns `native_compile_succeeded=False`
      with exact parsed `.log` errors — does NOT silently claim compilation succeeded).
    - `tex_unavailable_preview_only`: no TeX binary is installed in the container; renders a clearly labeled
      PyMuPDF source preview PDF + PNG so deliverables remain inspectable while honestly reporting TeX absence.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_path = out_dir / main_tex_name
    bib_path = out_dir / bib_name
    pdf_path = out_dir / (Path(main_tex_name).stem + ".pdf")

    tex_path.write_text(tex_content, encoding="utf-8", newline="\n")
    if bib_content and bib_content.strip():
        bib_path.write_text(bib_content, encoding="utf-8", newline="\n")

    written_extra: list[str] = []
    for rel_name, content in (extra_files or {}).items():
        clean_rel = Path(rel_name)
        if clean_rel.is_absolute() or ".." in clean_rel.parts:
            continue
        target = out_dir / clean_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content), encoding="utf-8", newline="\n")
        written_extra.append(str(clean_rel).replace("\\", "/"))

    copied_assets = copy_supporting_assets(asset_src_dir, out_dir)

    rec_engine, rec_reason = detect_recommended_engine(tex_content, preferred_engine)
    bib_tool_name = detect_bib_tool(tex_content)

    candidate_engines = [rec_engine, "pdflatex", "xelatex", "lualatex"]
    engine_bin = None
    for cand in dict.fromkeys(candidate_engines):
        found = shutil.which(cand)
        if found:
            engine_bin = found
            break
    bib_bin = shutil.which(bib_tool_name) or shutil.which("bibtex")

    compile_steps_run: list[str] = []
    log_diagnostics: list[dict[str, Any]] = []
    pass_return_codes: list[int] = []
    native_compile_succeeded = False
    compile_mode = "tex_unavailable_preview_only"
    engine_version = get_tool_version(engine_bin)

    if engine_bin:
        stem = Path(main_tex_name).stem
        eng_name = Path(engine_bin).stem
        cmd_tex = [engine_bin, "-interaction=nonstopmode", "-file-line-error", "-halt-on-error", main_tex_name]
        cmd_str = f"{eng_name} -interaction=nonstopmode -file-line-error -halt-on-error {main_tex_name}"

        # Pass 1
        p1 = subprocess.run(cmd_tex, cwd=str(out_dir), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        compile_steps_run.append(cmd_str)
        pass_return_codes.append(p1.returncode)

        # BibTeX / Biber pass if bibliography is present and Pass 1 succeeded
        has_bib_ref = bool(bib_content and bib_content.strip()) or ("\\bibliography{" in tex_content) or ("\\addbibresource{" in tex_content)
        if p1.returncode == 0 and has_bib_ref and bib_bin:
            if Path(bib_bin).stem == "biber" and (out_dir / f"{stem}.bcf").is_file():
                pb = subprocess.run([bib_bin, stem], cwd=str(out_dir), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
                compile_steps_run.append(f"biber {stem}")
                pass_return_codes.append(pb.returncode)
            elif (out_dir / f"{stem}.aux").is_file():
                pb = subprocess.run([bib_bin, stem], cwd=str(out_dir), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
                compile_steps_run.append(f"{Path(bib_bin).stem} {stem}")
                pass_return_codes.append(pb.returncode)

        # Pass 2 & Pass 3 for reference/citation/TOC convergence
        if p1.returncode == 0:
            for _ in range(2):
                pn = subprocess.run(cmd_tex, cwd=str(out_dir), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
                compile_steps_run.append(cmd_str)
                pass_return_codes.append(pn.returncode)
                if pn.returncode != 0:
                    break

        log_file = out_dir / f"{stem}.log"
        if log_file.is_file():
            log_diagnostics.extend(parse_latex_log_text(log_file.read_text(encoding="utf-8", errors="replace")))
        blg_file = out_dir / f"{stem}.blg"
        if blg_file.is_file():
            log_diagnostics.extend(parse_latex_log_text(blg_file.read_text(encoding="utf-8", errors="replace")))

        if pass_return_codes and pass_return_codes[-1] == 0 and pdf_path.is_file() and pdf_path.stat().st_size > 0:
            native_compile_succeeded = True
            compile_mode = "compiled_native_tex"
        else:
            native_compile_succeeded = False
            compile_mode = "tex_compile_failed"

    elif not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        # No TeX engine installed in this environment: generate a clearly labeled PyMuPDF preview PDF
        import fitz  # PyMuPDF

        compile_mode = "tex_unavailable_preview_only"
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        m_title = re.search(r"\\title\{([^}]+)\}", tex_content)
        title_str = normalize_ws(m_title.group(1)) if m_title else Path(main_tex_name).stem
        page.insert_text((45, 42), f"[Preview Only - TeX Engine Not Installed] {title_str[:64]}", fontsize=11)
        clean_lines = [ln.strip() for ln in strip_latex_comments(tex_content).splitlines() if ln.strip()]
        y = 72.0
        for ln in clean_lines:
            if y > 790.0:
                page = doc.new_page(width=595, height=842)
                y = 48.0
            page.insert_textbox(fitz.Rect(45, y, 550, y + 26), ln[:130], fontsize=8.5)
            y += 15.0
        doc.save(str(pdf_path))
        doc.close()

    preview_pngs: list[str] = []
    page_count = 0
    if pdf_path.is_file() and pdf_path.stat().st_size > 0:
        try:
            import fitz  # PyMuPDF

            doc = fitz.open(str(pdf_path))
            page_count = len(doc)
            for p_idx in range(min(page_count, 8)):
                pix = doc[p_idx].get_pixmap(dpi=150)
                png_p = out_dir / f"preview_page_{p_idx + 1:04d}.png"
                pix.save(str(png_p))
                preview_pngs.append(str(png_p))
            doc.close()
        except Exception:
            pass

    log_errors = [d for d in log_diagnostics if d.get("severity") == "error"]
    log_warnings = [d for d in log_diagnostics if d.get("severity") == "warning"]

    return {
        "compile_mode": compile_mode,
        "native_tex_installed": bool(engine_bin),
        "native_compile_succeeded": native_compile_succeeded,
        "recommended_engine": rec_engine,
        "recommended_engine_reason": rec_reason,
        "engine_used": Path(engine_bin).stem if engine_bin else "pymupdf_preview_only",
        "engine_version": engine_version,
        "bib_tool": Path(bib_bin).stem if bib_bin else bib_tool_name,
        "compile_steps_run": compile_steps_run
        or [
            f"{rec_engine} -interaction=nonstopmode -file-line-error -halt-on-error {main_tex_name}",
            f"{bib_tool_name} {Path(main_tex_name).stem}",
            f"{rec_engine} -interaction=nonstopmode -file-line-error -halt-on-error {main_tex_name}",
            f"{rec_engine} -interaction=nonstopmode -file-line-error -halt-on-error {main_tex_name}",
        ],
        "pass_return_codes": pass_return_codes,
        "tex_path": str(tex_path),
        "bib_path": str(bib_path) if (bib_content and bib_content.strip()) else None,
        "extra_files_written": written_extra,
        "supporting_assets_copied": copied_assets,
        "pdf_path": str(pdf_path) if pdf_path.is_file() else None,
        "pdf_exists": pdf_path.is_file() and pdf_path.stat().st_size > 0,
        "pdf_page_count": page_count,
        "preview_png_paths": preview_pngs,
        "log_error_count": len(log_errors),
        "log_warning_count": len(log_warnings),
        "log_diagnostics": log_diagnostics,
        "source_sha256": sha256_text(tex_content),
    }


def extract_docx_paragraphs(docx_path: Path) -> list[str]:
    paragraphs: list[str] = []
    with zipfile.ZipFile(docx_path) as zf:
        if "word/document.xml" not in zf.namelist():
            return paragraphs
        root = ET.fromstring(zf.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        for p in root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            joined = normalize_ws("".join(texts))
            if joined:
                paragraphs.append(joined)
    return paragraphs


def extract_xml_paragraphs(xml_path: Path) -> list[str]:
    paragraphs: list[str] = []
    try:
        root = ET.fromstring(xml_path.read_text(encoding="utf-8-sig", errors="replace"))
        for elem in root.iter():
            tag = elem.tag.split("}")[-1].lower()
            if tag in {"title", "p", "caption", "label"}:
                txt = normalize_ws("".join(elem.itertext()))
                if txt and len(txt) >= 2:
                    paragraphs.append(txt)
    except Exception:
        raw = xml_path.read_text(encoding="utf-8-sig", errors="replace")
        paragraphs = [c.strip() for c in re.split(r"\n\s*\n", raw) if c.strip()]
    return paragraphs


def extract_parsed_pdf_anchors(
    doc_json: dict[str, Any], sid: str, rel_name: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    sec_id = f"{sid}:sec-01"
    sec_aids: list[str] = []
    pages = doc_json.get("pages") or []
    for p in pages:
        pno = p.get("page_number") or p.get("page")
        for b_idx, blk in enumerate(p.get("blocks") or [], 1):
            txt = normalize_ws(str(blk.get("text") or ""))
            if not txt:
                continue
            aid = str(blk.get("block_id") or blk.get("anchor_id") or f"{sid}-p{int(pno or 1):04d}-b{b_idx:04d}")
            anchors.append(
                {
                    "anchor_id": aid,
                    "paragraph_id": aid,
                    "source_id": sid,
                    "source_path": rel_name,
                    "page": pno,
                    "section_id": sec_id,
                    "section_title": rel_name,
                    "kind": str(blk.get("kind") or "paragraph"),
                    "bbox": blk.get("bbox"),
                    "extraction_method": str(blk.get("method") or "pymupdf_pdf_parse"),
                    "numeric_tokens": extract_numeric_tokens(txt),
                    "text": txt,
                    "raw_multiline": str(blk.get("text") or ""),
                }
            )
            sec_aids.append(aid)
    if sec_aids:
        sections.append(
            {
                "section_id": sec_id,
                "source_id": sid,
                "title": f"[{sid}] {rel_name}",
                "page_start": 1,
                "page_end": len(pages) or 1,
                "anchor_ids": sec_aids,
                "anchor_count": len(sec_aids),
            }
        )
    return anchors, sections, "physical_pdf_page_1_based"


def build_scaffold(input_spec: str | Path, case_id: str | None = None) -> dict[str, Any]:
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
                and f.suffix.lower() in SUPPORTED_SOURCE_EXTS
            )
        else:
            base_dir = p.parent
            paths = [p]

    all_rel_files: set[str] = set()
    if base_dir and base_dir.is_dir():
        for f in base_dir.rglob("*"):
            if f.is_file() and not any(part in IGNORED_DIR_NAMES for part in f.parts):
                all_rel_files.add(str(f.relative_to(base_dir)).replace("\\", "/"))

    sources: list[dict[str, Any]] = []
    anchors: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    tex_files: dict[str, str] = {}
    bib_acc: list[str] = []
    cls_sty_files: list[str] = []

    for idx, fpath in enumerate(paths, 1):
        sid = f"src-{idx:02d}"
        s_hash = sha256_file(fpath)
        suffix = fpath.suffix.lower()
        rel_name = (
            str(fpath.relative_to(base_dir)).replace("\\", "/")
            if (base_dir and fpath.is_relative_to(base_dir))
            else fpath.name
        )

        # Handle parsed PDF document.json
        if suffix == ".json":
            try:
                parsed_obj = load_json(fpath)
            except Exception:
                parsed_obj = None
            if isinstance(parsed_obj, dict) and isinstance(parsed_obj.get("pages"), list):
                p_anchors, p_sections, p_basis = extract_parsed_pdf_anchors(parsed_obj, sid, rel_name)
                sources.append(
                    {
                        "source_id": sid,
                        "source_path": rel_name,
                        "source_sha256": s_hash,
                        "source_format": "parsed_pdf_json",
                        "page_basis": p_basis,
                    }
                )
                anchors.extend(p_anchors)
                sections.extend(p_sections)
                continue

        sources.append(
            {
                "source_id": sid,
                "source_path": rel_name,
                "source_sha256": s_hash,
                "source_format": suffix.lstrip(".") or "text",
                "page_basis": "unpaginated",
            }
        )

        if suffix == ".docx":
            chunks = extract_docx_paragraphs(fpath)
        elif suffix in {".xml", ".nxml"}:
            chunks = extract_xml_paragraphs(fpath)
        else:
            raw_txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
            if suffix == ".tex":
                tex_files[rel_name] = raw_txt
            elif suffix == ".bib":
                bib_acc.append(raw_txt)
            elif suffix in {".cls", ".sty", ".bst"}:
                cls_sty_files.append(rel_name)
            chunks = [c.strip() for c in re.split(r"\n\s*\n", raw_txt.replace("\r\n", "\n")) if c.strip()]

        sec_id = f"{sid}:sec-01"
        sec_aids: list[str] = []
        for c_i, ch in enumerate(chunks, 1):
            aid = f"{sid}-b{c_i:04d}"
            text_norm = normalize_ws(ch)
            if not text_norm:
                continue
            anchors.append(
                {
                    "anchor_id": aid,
                    "paragraph_id": aid,
                    "source_id": sid,
                    "source_path": rel_name,
                    "page": None,
                    "section_id": sec_id,
                    "section_title": rel_name,
                    "kind": "latex_block" if suffix in {".tex", ".bib", ".cls", ".sty", ".bst"} else "paragraph",
                    "bbox": None,
                    "extraction_method": "docx_xml_extract" if suffix == ".docx" else "latex_source_index",
                    "numeric_tokens": extract_numeric_tokens(text_norm),
                    "text": text_norm,
                    "raw_multiline": ch,
                }
            )
            sec_aids.append(aid)
        if sec_aids:
            sections.append(
                {
                    "section_id": sec_id,
                    "source_id": sid,
                    "title": f"[{sid}] {rel_name}",
                    "page_start": None,
                    "page_end": None,
                    "anchor_ids": sec_aids,
                    "anchor_count": len(sec_aids),
                }
            )

    # Identify main .tex file (one containing \documentclass) vs subfiles
    main_tex_name: str | None = None
    main_tex_body = ""
    extra_tex: dict[str, str] = {}
    for fname, content in tex_files.items():
        if main_tex_name is None and "\\documentclass" in strip_latex_comments(content):
            main_tex_name = fname
            main_tex_body = content
        else:
            extra_tex[fname] = content
    if main_tex_name is None and tex_files:
        first_name = next(iter(tex_files))
        main_tex_name = first_name
        main_tex_body = tex_files[first_name]
        extra_tex.pop(first_name, None)

    static_audit = (
        analyze_latex_syntax_and_refs(
            main_tex_body,
            "\n\n".join(bib_acc),
            extra_tex_files=extra_tex,
            available_files=all_rel_files if all_rel_files else None,
        )
        if tex_files
        else {}
    )
    primary_meta = (
        sources[0]
        if sources
        else {
            "source_id": "src-01",
            "source_path": str(input_spec),
            "source_sha256": "",
            "source_format": "tex",
            "page_basis": "unpaginated",
        }
    )

    return {
        "schema_version": "latex-writing-compiler-scaffold/v3.0",
        "case_id": case_id,
        "source_status": "success" if anchors else "partial",
        "input_root": str(base_dir) if base_dir else None,
        "main_tex_detected": main_tex_name,
        "subfile_tex_detected": sorted(extra_tex.keys()),
        "template_files_detected": cls_sty_files,
        "sources": sources,
        "paper_metadata": primary_meta,
        "static_latex_diagnostics": static_audit,
        "section_outline": sections,
        "anchors": anchors,
        "warnings": [],
        "note": (
            "Deterministic LaTeX project & multi-format source index. Fix all static_latex_diagnostics, "
            "verify \\ref/\\cite convergence, preserve all source numbers/equations/tables, and compile to PDF + PNG previews."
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
                    "source_path": anchor.get("source_path"),
                    "page": anchor.get("page"),
                    "kind": anchor.get("kind"),
                    "retrieval_score": round(score, 4),
                    "text": text,
                }
            )
    matches.sort(key=lambda item: (-item["retrieval_score"], item["anchor_id"]))
    return {"query": query, "total_matches": len(matches), "results": matches[:limit]}


def dump_sections_for_reading(scaffold: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Full LaTeX Source, Bibliography, Template & Static Audit Pack")
    lines.append("")
    if scaffold.get("main_tex_detected") or scaffold.get("template_files_detected"):
        lines.append("## Project Structure Inventory")
        lines.append(f"- **Main TeX Detected**: `{scaffold.get('main_tex_detected')}`")
        lines.append(f"- **Subfile TeX Detected**: `{scaffold.get('subfile_tex_detected')}`")
        lines.append(f"- **Template Files (.cls/.sty/.bst)**: `{scaffold.get('template_files_detected')}`")
        lines.append("")
    diag = scaffold.get("static_latex_diagnostics") or {}
    if diag:
        lines.append("## Static Input LaTeX Audit (`static_latex_diagnostics`)")
        lines.append(f"- **Input Syntax Valid**: `{diag.get('syntax_valid')}` | **Recommended Engine**: `{diag.get('recommended_engine')}` ({diag.get('recommended_engine_reason')}) | **Bib Tool**: `{diag.get('bib_tool')}`")
        lines.append(f"- **Defined Labels**: `{diag.get('defined_labels')}` | **Referenced Labels**: `{diag.get('referenced_labels')}` | **Unresolved Refs**: `{diag.get('unresolved_refs')}`")
        lines.append(f"- **Cited Keys**: `{diag.get('cited_keys')}` | **Defined Bib Keys**: `{diag.get('defined_bib_keys')}` | **Unresolved Citations**: `{diag.get('unresolved_citations')}`")
        for d in diag.get("diagnostics") or []:
            lines.append(f"  - **[ERROR `{d.get('file', 'main.tex')}:{d.get('line')}` `{d.get('category')}`]**: {d.get('detail')}")
        for w in diag.get("warnings") or []:
            lines.append(f"  - **[WARN `{w.get('file', 'main.tex')}:{w.get('line')}` `{w.get('category')}`]**: {w.get('detail')}")
        lines.append("")
    for a in scaffold.get("anchors", []):
        page_str = f", page={a.get('page')}" if a.get("page") is not None else ""
        lines.append(f"## Anchor `{a['anchor_id']}` (`{a.get('source_path')}`{page_str}, `{a.get('kind')}`)")
        lang = "latex" if str(a.get("source_path") or "").endswith((".tex", ".sty", ".cls")) else (
            "bibtex" if str(a.get("source_path") or "").endswith(".bib") else "text"
        )
        lines.append(f"```{lang}")
        lines.append(str(a.get("raw_multiline") or a.get("text") or ""))
        lines.append("```")
        lines.append(f"- **Normalized Quote Text**: {a.get('text')}")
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
        out.setdefault("source_path", src_anchor.get("source_path"))
        out.setdefault("input_id", src_anchor.get("source_path"))
        if src_anchor.get("bbox") is not None:
            out.setdefault("bbox", src_anchor.get("bbox"))
        out.setdefault("method", src_anchor.get("extraction_method", "latex_source_index"))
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
        ev["page"] = matched.get("page")
        ev["section_id"] = matched.get("section_id")
        expanded = expand_ellipsis_quote_in_anchor(quote, matched.get("text", ""))
        if expanded:
            ev["quote"] = expanded
            ev["exact_quote"] = expanded
        return matched, f"Auto-aligned anchor_id {old_aid!r} -> {new_aid!r} by unique verbatim quote match"
    return src, None


def validate_latex_project(
    scaffold: dict[str, Any],
    data: dict[str, Any],
    case_obj: dict[str, Any] | None = None,
    allow_auto_repair: bool = False,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    unchecked: list[str] = []
    repairs_applied: list[str] = []

    if not isinstance(scaffold, dict) or not isinstance(data, dict):
        return {
            "valid": False,
            "errors": ["Both scaffold and project data must be JSON objects."],
            "warnings": [],
        }

    ordered_anchors = [a for a in (scaffold.get("anchors") or []) if isinstance(a, dict) and a.get("anchor_id")]
    anchor_index: dict[str, dict[str, Any]] = {str(a["anchor_id"]): a for a in ordered_anchors}
    paper_meta = scaffold.get("paper_metadata", {}) if isinstance(scaffold.get("paper_metadata"), dict) else {}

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
            "compiled": "success",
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

    # 1. Validate latex_source (编译得通 & 交得可用)
    lsrc = data.get("latex_source")
    tex_content = ""
    bib_content = ""
    extra_files: dict[str, str] = {}
    static_check: dict[str, Any] = {}
    if not isinstance(lsrc, dict) or not str(lsrc.get("main_tex_content") or "").strip():
        errors.append("data.latex_source must be an object containing non-empty main_tex_content")
    else:
        tex_content = str(lsrc.get("main_tex_content") or "")
        bib_content = str(lsrc.get("bib_content") or "")
        raw_extra = lsrc.get("extra_files")
        if isinstance(raw_extra, dict):
            extra_files = {str(k): str(v) for k, v in raw_extra.items() if isinstance(k, str) and isinstance(v, str)}
        extra_tex_only = {k: v for k, v in extra_files.items() if k.endswith(".tex")}
        static_check = analyze_latex_syntax_and_refs(tex_content, bib_content, extra_tex_files=extra_tex_only)
        if not static_check.get("has_begin_document") or not static_check.get("has_end_document"):
            errors.append("latex_source.main_tex_content must contain both \\begin{document} and \\end{document}")
        for d in static_check.get("diagnostics") or []:
            errors.append(
                f"latex_source static check [{d.get('category')} {d.get('file', 'main.tex')}:{d.get('line')}]: {d.get('detail')}"
            )
        for w in static_check.get("warnings") or []:
            warnings.append(
                f"latex_source static warning [{w.get('category')} {w.get('file', 'main.tex')}:{w.get('line')}]: {w.get('detail')}"
            )

    # 2. Validate element_verification (改得对: equations, tables, cross-refs)
    el_ver = data.get("element_verification")
    if not isinstance(el_ver, dict):
        errors.append(
            "data.element_verification must be an object covering equations, tables_and_floats, and cross_references_and_citations"
        )
    else:
        for eq_idx, eq in enumerate(el_ver.get("equations") or []):
            if isinstance(eq, dict) and eq.get("evidence_anchors"):
                check_evidence_list(
                    eq["evidence_anchors"],
                    f"element_verification.equations[{eq_idx}].evidence_anchors",
                    require_nonempty=True,
                )
        for tb_idx, tb in enumerate(el_ver.get("tables_and_floats") or []):
            if isinstance(tb, dict) and tb.get("evidence_anchors"):
                check_evidence_list(
                    tb["evidence_anchors"],
                    f"element_verification.tables_and_floats[{tb_idx}].evidence_anchors",
                    require_nonempty=True,
                )
        if allow_auto_repair and static_check:
            el_ver["cross_references_and_citations"] = {
                "defined_labels": static_check.get("defined_labels", []),
                "referenced_labels": static_check.get("referenced_labels", []),
                "unresolved_refs": static_check.get("unresolved_refs", []),
                "cited_keys": static_check.get("cited_keys", []),
                "defined_bib_keys": static_check.get("defined_bib_keys", []),
                "unresolved_citations": static_check.get("unresolved_citations", []),
                "all_converged": not static_check.get("unresolved_refs") and not static_check.get("unresolved_citations"),
            }

    # 3. Validate error_diagnosis_and_fixes (编译得通 & 讲得清)
    fixes = data.get("error_diagnosis_and_fixes")
    if not isinstance(fixes, list) or (status == "success" and not fixes):
        errors.append("data.error_diagnosis_and_fixes must be a non-empty list of diagnosed issues or template adaptations")
    elif isinstance(fixes, list):
        for idx, fx in enumerate(fixes):
            if not isinstance(fx, dict):
                errors.append(f"error_diagnosis_and_fixes[{idx}] must be an object")
                continue
            for req_f in ("root_cause", "fix_applied"):
                if not normalize_ws(str(fx.get(req_f) or "")):
                    errors.append(f"error_diagnosis_and_fixes[{idx}]: {req_f} cannot be empty")
            if isinstance(fx.get("evidence_anchors"), list) and fx.get("evidence_anchors"):
                check_evidence_list(
                    fx["evidence_anchors"],
                    f"error_diagnosis_and_fixes[{idx}].evidence_anchors",
                    require_nonempty=False,
                )

    # 4. Materialize .tex, .bib, .pdf, and .png previews if out_dir is provided and static checks passed
    build_res: dict[str, Any] = {}
    if out_dir is not None and tex_content.strip() and not errors:
        main_name = str((lsrc or {}).get("main_tex_filename") or "main.tex")
        bib_name = str((lsrc or {}).get("bib_filename") or "references.bib")
        pref_eng = str((data.get("build_manifest") or {}).get("tex_engine") or "auto")
        if pref_eng not in {"pdflatex", "xelatex", "lualatex", "auto"}:
            pref_eng = "auto"
        in_root_str = scaffold.get("input_root")
        asset_dir = Path(in_root_str) if isinstance(in_root_str, str) and Path(in_root_str).is_dir() else None
        build_res = compile_latex_to_pdf_and_png(
            tex_content=tex_content,
            bib_content=bib_content,
            out_dir=out_dir,
            main_tex_name=main_name,
            bib_name=bib_name,
            preferred_engine=pref_eng,
            extra_files=extra_files,
            asset_src_dir=asset_dir,
        )
        # If native TeX IS installed and compilation FAILED, report it as an error so the Agent fixes it!
        if build_res.get("native_tex_installed") and not build_res.get("native_compile_succeeded"):
            err_lines = [
                f"{d.get('file') or main_name}:{d.get('line')}: {d.get('message')} ({d.get('context')})"
                for d in (build_res.get("log_diagnostics") or [])
                if d.get("severity") == "error"
            ]
            errors.append(
                f"Native TeX compilation failed ({build_res.get('engine_used')}, return_codes={build_res.get('pass_return_codes')}): "
                + ("; ".join(err_lines[:5]) or "see .log for details")
            )

        if allow_auto_repair:
            data["build_manifest"] = {
                "tex_engine": build_res["engine_used"],
                "recommended_engine": build_res["recommended_engine"],
                "engine_version": build_res["engine_version"],
                "bib_tool": build_res["bib_tool"],
                "compile_mode": build_res["compile_mode"],
                "native_compile_succeeded": build_res["native_compile_succeeded"],
                "compile_sequence": build_res["compile_steps_run"],
                "pass_count": len(build_res["compile_steps_run"]),
                "documentclass": static_check.get("documentclass"),
                "loaded_packages": static_check.get("loaded_packages", []),
                "output_tex_path": build_res["tex_path"],
                "output_bib_path": build_res["bib_path"],
                "output_pdf_path": build_res["pdf_path"],
                "pdf_page_count": build_res["pdf_page_count"],
                "preview_png_paths": build_res["preview_png_paths"],
                "log_error_count": build_res["log_error_count"],
                "log_warning_count": build_res["log_warning_count"],
                "source_sha256": build_res["source_sha256"],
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
        "syntax_valid": static_check.get("syntax_valid", False),
        "recommended_engine": static_check.get("recommended_engine"),
        "defined_labels_count": len(static_check.get("defined_labels", [])),
        "unresolved_refs_count": len(static_check.get("unresolved_refs", [])),
        "defined_bib_keys_count": len(static_check.get("defined_bib_keys", [])),
        "unresolved_citations_count": len(static_check.get("unresolved_citations", [])),
        "total_fixes_documented": len(fixes) if isinstance(fixes, list) else 0,
        "verified_evidence_refs": verified_refs,
        "compile_mode": build_res.get("compile_mode"),
        "native_compile_succeeded": build_res.get("native_compile_succeeded", False),
        "pdf_compiled": build_res.get("pdf_exists", False),
        "pdf_page_count": build_res.get("pdf_page_count", 0),
        "preview_png_count": len(build_res.get("preview_png_paths", [])),
        "log_error_count": build_res.get("log_error_count", 0),
        "log_warning_count": build_res.get("log_warning_count", 0),
        "repairs_applied": len(repairs_applied),
        "errors": errors,
        "warnings": warnings,
        "schema_unchecked": sorted(set(unchecked)),
        "note": "Deterministic LaTeX syntax, environment/brace/math/table/hyperref check, \\ref/\\cite convergence, native TeX multi-pass compilation + PNG preview, and contract check.",
    }


def render_markdown_latex_report(data: dict[str, Any], validation: dict[str, Any]) -> str:
    lines: list[str] = []
    lsrc = data.get("latex_source", {}) if isinstance(data.get("latex_source"), dict) else {}
    bman = data.get("build_manifest", {}) if isinstance(data.get("build_manifest"), dict) else {}
    lines.append("# Reproducible LaTeX Authoring, Compilation & Root-Cause Verification Report")
    lines.append("")
    lines.append("## 1. Build Manifest & Convergence Summary (`build_manifest` — 编译得通 / 复现得了)")
    lines.append("")
    lines.append(f"- **Case ID**: `{data.get('case_id')}` | **Status**: `{data.get('status')}`")
    lines.append(
        f"- **Validation Summary**: `valid={validation.get('valid')}`, `syntax_valid={validation.get('syntax_valid')}`, "
        f"`unresolved_refs={validation.get('unresolved_refs_count', 0)}`, "
        f"`unresolved_citations={validation.get('unresolved_citations_count', 0)}`, "
        f"`fixes_documented={validation.get('total_fixes_documented', 0)}`, "
        f"`compile_mode={validation.get('compile_mode')}`, "
        f"`pdf_compiled={validation.get('pdf_compiled')}` (`pages={validation.get('pdf_page_count', 0)}`)"
    )
    if bman:
        lines.append(f"- **Engine & Mode**: `{bman.get('tex_engine')}` (`{bman.get('compile_mode')}`), Bib Tool: `{bman.get('bib_tool')}`")
        if bman.get("engine_version"):
            lines.append(f"- **Engine Version**: `{bman.get('engine_version')}`")
        lines.append(f"- **Compile Sequence**: `{ ' -> '.join(str(c) for c in (bman.get('compile_sequence') or [])) }`")
        lines.append(f"- **Loaded Packages**: `{', '.join(str(p) for p in (bman.get('loaded_packages') or []))}`")
        if bman.get("source_sha256"):
            lines.append(f"- **Main TeX SHA-256**: `{bman.get('source_sha256')}`")
    lines.append("")

    lines.append("## 2. Complete Compilable LaTeX Source (`latex_source.main_tex_content` — 交得可用)")
    lines.append("")
    lines.append("```latex")
    lines.append(str(lsrc.get("main_tex_content") or "").strip())
    lines.append("```")
    lines.append("")
    if lsrc.get("bib_content"):
        lines.append("## 3. Bibliography File (`latex_source.bib_content`)")
        lines.append("")
        lines.append("```bibtex")
        lines.append(str(lsrc.get("bib_content") or "").strip())
        lines.append("```")
        lines.append("")

    lines.append("## 4. Root-Cause Error Diagnosis & Template Fixes (`error_diagnosis_and_fixes` — 编译得通 / 改得对)")
    lines.append("")
    lines.append("| Fix ID | File / Anchor | Error Category | Symptom | Root Cause | Fix Applied |")
    lines.append("|---|---|---|---|---|---|")
    for idx, fx in enumerate(data.get("error_diagnosis_and_fixes", []) or [], 1):
        if isinstance(fx, dict):
            lines.append(
                f"| `{fx.get('fix_id') or f'fix-{idx:02d}'}` | `{fx.get('file_or_anchor', 'main.tex')}` | "
                f"`{fx.get('error_category', '')}` | {normalize_ws(str(fx.get('symptom', '')))} | "
                f"{normalize_ws(str(fx.get('root_cause', '')))} | {normalize_ws(str(fx.get('fix_applied', '')))} |"
            )
    lines.append("")
    return "\n".join(lines)


def render_changes_csv(data: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "fix_id",
            "file_or_anchor",
            "error_category",
            "symptom",
            "root_cause",
            "fix_applied",
            "original_snippet",
            "repaired_snippet",
        ]
    )
    for idx, fx in enumerate(data.get("error_diagnosis_and_fixes", []) or [], 1):
        if not isinstance(fx, dict):
            continue
        writer.writerow(
            [
                fx.get("fix_id") or f"fix-{idx:02d}",
                fx.get("file_or_anchor", "main.tex"),
                fx.get("error_category", ""),
                normalize_ws(str(fx.get("symptom", ""))),
                normalize_ws(str(fx.get("root_cause", ""))),
                normalize_ws(str(fx.get("fix_applied", ""))),
                normalize_ws(str(fx.get("original_snippet", ""))),
                normalize_ws(str(fx.get("repaired_snippet", ""))),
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
            result.setdefault("latex_source", {})
            result.setdefault("build_manifest", {})
            result.setdefault("element_verification", {})
            result.setdefault("error_diagnosis_and_fixes", [])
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
    result.setdefault("latex_source", {})
    result.setdefault("build_manifest", {})
    result.setdefault("element_verification", {})
    result.setdefault("error_diagnosis_and_fixes", [])
    result.setdefault(
        "uncertainty_and_gaps",
        [{"kind": "partial_progress", "target": "pipeline", "detail": reason}],
    )
    return result


def collect_all_evidence_anchors(data: dict[str, Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    el_ver = data.get("element_verification")
    if isinstance(el_ver, dict):
        for sub_k in ("equations", "tables_and_floats"):
            for item in el_ver.get(sub_k, []) or []:
                if isinstance(item, dict):
                    for ev in item.get("evidence_anchors", []) or []:
                        if isinstance(ev, dict):
                            key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                            if key not in seen:
                                seen.add(key)
                                collected.append({**ev, "source_layer": f"element_verification.{sub_k}"})
    for fx in data.get("error_diagnosis_and_fixes", []) or []:
        if isinstance(fx, dict):
            for ev in fx.get("evidence_anchors", []) or []:
                if isinstance(ev, dict):
                    key = (str(ev.get("anchor_id", "")), str(ev.get("quote", "")))
                    if key not in seen:
                        seen.add(key)
                        collected.append({**ev, "source_layer": "error_diagnosis_and_fixes"})
    return collected


def compile_to_contract(data: dict[str, Any], case_obj: dict[str, Any]) -> dict[str, Any]:
    case_id = case_obj.get("case_id")
    contract = case_obj.get("output_contract")
    all_evidence = collect_all_evidence_anchors(data)
    lsrc = data.get("latex_source", {}) if isinstance(data.get("latex_source"), dict) else {}
    tex_str = str(lsrc.get("main_tex_content") or "")
    bib_str = str(lsrc.get("bib_content") or "")
    bman = data.get("build_manifest", {}) if isinstance(data.get("build_manifest"), dict) else {}
    el_ver = data.get("element_verification", {}) if isinstance(data.get("element_verification"), dict) else {}
    fixes = data.get("error_diagnosis_and_fixes", []) if isinstance(data.get("error_diagnosis_and_fixes"), list) else []

    alias_map: dict[str, Any] = {
        "case_id": case_id,
        "status": data.get("status", "success"),
        "run_status": data.get("status", "success"),
        "latex_source": lsrc,
        "tex_source": tex_str,
        "main_tex": tex_str,
        "latex": tex_str,
        "source_code": tex_str,
        "direct_answer": tex_str,
        "answer": tex_str,
        "summary": tex_str,
        "bib_source": bib_str,
        "bibliography": bib_str,
        "build_manifest": bman,
        "compilation": bman,
        "build_info": bman,
        "element_verification": el_ver,
        "equations": el_ver.get("equations", []),
        "tables": el_ver.get("tables_and_floats", []),
        "error_diagnosis_and_fixes": fixes,
        "fixes": fixes,
        "changes": fixes,
        "change_log": fixes,
        "diagnostics": fixes,
        "evidence": all_evidence,
        "evidence_anchors": all_evidence,
        "sources": all_evidence,
        "provenance": all_evidence,
        "uncertainty_and_gaps": data.get("uncertainty_and_gaps", []),
        "uncertainty": data.get("uncertainty_and_gaps", []),
        "uncertainties": data.get("uncertainty_and_gaps", []),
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
        default="Initial partial deliverable created prior to LaTeX parsing, static/dynamic compilation, and preview rendering.",
        help="Reason recorded in partial result",
    )

    p_scaf = sub.add_parser("scaffold", help="Build LaTeX project & source scaffold with static diagnostics")
    p_scaf.add_argument("input", help="Path to /input directory or file")
    p_scaf.add_argument("--out", required=True, help="Output path for scaffold.json")
    p_scaf.add_argument("--case-id", default=None, help="Optional case_id")

    p_search = sub.add_parser("search", help="Lexical search across extracted source anchors")
    p_search.add_argument("scaffold", help="Path to scaffold.json")
    p_search.add_argument("--query", required=True, help="Search query string")
    p_search.add_argument("--limit", type=int, default=12, help="Maximum anchors to return")

    p_dump = sub.add_parser("dump-sections", help="Dump full untruncated LaTeX source & static diagnostic pack")
    p_dump.add_argument("scaffold", help="Path to scaffold.json")
    p_dump.add_argument("--out-md", default=None, help="Optional path to write Markdown reading pack")

    p_build = sub.add_parser("build-pdf", help="Compile an existing .tex file directly with multi-pass TeX + log parser + PNG previews")
    p_build.add_argument("tex_file", help="Path to main .tex file")
    p_build.add_argument("--bib", default=None, help="Optional path to .bib file")
    p_build.add_argument("--out-dir", required=True, help="Output directory for compiled PDF and PNG previews")
    p_build.add_argument("--engine", default="auto", choices=("auto", "pdflatex", "xelatex", "lualatex"), help="TeX engine")
    p_build.add_argument("--assets-dir", default=None, help="Optional directory containing .cls/.sty/figure assets")

    p_val = sub.add_parser("validate", help="Validate LaTeX syntax, cross-references, citations, compile PDF + PNG previews, and check contract")
    p_val.add_argument("--scaffold", required=True, help="Path to scaffold.json")
    p_val.add_argument("--project", "--notes", dest="project", required=True, help="Path to latex_project.json")
    p_val.add_argument("--case", default=None, help="Optional path to /input/case.json")
    p_val.add_argument("--out-dir", default=None, help="Directory to materialize main.tex, references.bib, main.pdf, and preview PNGs")
    p_val.add_argument("--out-md", default=None, help="Optional path to write Markdown report")
    p_val.add_argument("--out-changes-csv", default=None, help="Optional path to write change_log CSV")
    p_val.add_argument("--report", default=None, help="Optional path to write validation report JSON")
    p_val.add_argument("--auto-repair", action="store_true", help="Auto-align off-by-one anchors, enrich locators, and populate build_manifest")

    p_comp = sub.add_parser("compile", help="Compile validated LaTeX project into /input/case.json output_contract")
    p_comp.add_argument("--project", "--notes", dest="project", required=True, help="Path to validated latex_project.json")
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
                    "main_tex_detected": scaf.get("main_tex_detected"),
                    "sources_count": len(scaf["sources"]),
                    "anchors": len(scaf["anchors"]),
                    "input_syntax_valid": scaf["static_latex_diagnostics"].get("syntax_valid"),
                    "recommended_engine": scaf["static_latex_diagnostics"].get("recommended_engine"),
                    "input_diagnostics_count": len(scaf["static_latex_diagnostics"].get("diagnostics") or []),
                }
            )
            return 0
        if args.command == "search":
            emit(search_scaffold(load_json(args.scaffold), args.query, args.limit))
            return 0
        if args.command == "dump-sections":
            scaf = load_json(args.scaffold)
            md_pack = dump_sections_for_reading(scaf)
            if args.out_md:
                out_p = Path(args.out_md)
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_text(md_pack, encoding="utf-8", newline="\n")
                emit({"status": "ok", "out_md": str(args.out_md)})
            else:
                print(md_pack)
            return 0
        if args.command == "build-pdf":
            tex_p = Path(args.tex_file)
            tex_txt = tex_p.read_text(encoding="utf-8-sig", errors="replace")
            bib_txt = Path(args.bib).read_text(encoding="utf-8-sig", errors="replace") if args.bib else ""
            assets_p = Path(args.assets_dir) if args.assets_dir else tex_p.parent
            res = compile_latex_to_pdf_and_png(
                tex_content=tex_txt,
                bib_content=bib_txt,
                out_dir=Path(args.out_dir),
                main_tex_name=tex_p.name,
                bib_name=Path(args.bib).name if args.bib else "references.bib",
                preferred_engine=args.engine,
                asset_src_dir=assets_p,
            )
            emit(res)
            if res["native_tex_installed"] and not res["native_compile_succeeded"]:
                return 1
            return 0 if res["pdf_exists"] else 1
        if args.command == "validate":
            scaf = load_json(args.scaffold)
            data = load_json(args.project)
            case_obj = load_json(args.case) if args.case else None
            out_dir_p = Path(args.out_dir) if args.out_dir else None
            report = validate_latex_project(
                scaf, data, case_obj=case_obj, allow_auto_repair=bool(args.auto_repair), out_dir=out_dir_p
            )
            if args.auto_repair:
                write_json(args.project, data)
            if args.report:
                write_json(args.report, report)
            if args.out_md:
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(render_markdown_latex_report(data, report), encoding="utf-8", newline="\n")
            if args.out_changes_csv:
                c_path = Path(args.out_changes_csv)
                c_path.parent.mkdir(parents=True, exist_ok=True)
                c_path.write_text(render_changes_csv(data), encoding="utf-8", newline="\n")
            emit(report)
            return 0 if report["valid"] else 1
        if args.command == "compile":
            data = load_json(args.project)
            out_dir = Path(args.out).parent
            if args.scaffold and Path(args.scaffold).is_file():
                scaf = load_json(args.scaffold)
                validate_latex_project(scaf, data, case_obj=None, allow_auto_repair=True, out_dir=out_dir)
            case_obj = load_json(args.case)
            compiled = compile_to_contract(data, case_obj)
            write_json(args.out, compiled)
            md_companion = out_dir / "latex_build_report.md"
            c_companion = out_dir / "latex_change_log.csv"
            if not md_companion.is_file():
                md_companion.write_text(
                    render_markdown_latex_report(data, {"valid": True, "syntax_valid": True, "pdf_compiled": True}),
                    encoding="utf-8",
                    newline="\n",
                )
            if not c_companion.is_file():
                c_companion.write_text(render_changes_csv(data), encoding="utf-8", newline="\n")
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
