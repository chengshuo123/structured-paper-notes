"""Conservative, side-effect-free output-contract projection.

Only compile_result's report['valid'] authorizes publication.  An invalid candidate
is still returned: the caller must keep any previously published result.  initialize
returns an intentionally partial candidate; validate it with compile_result to get
its report.  No evidence, enum value, numeric result, or success status is invented.
jsonschema >= 4 is optional; the stdlib fallback reports unsupported constraints.
"""
from __future__ import annotations

from copy import deepcopy
import re
from typing import Any
from urllib.parse import unquote

__all__ = ["initialize", "compile_result", "check_schema"]
_MISSING = object()
_TYPES = {"object", "array", "string", "number", "integer", "boolean", "null"}
_ANNOTATIONS = {"title", "description", "default", "examples", "$comment", "readOnly", "writeOnly", "deprecated"}
_MAPS = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")
_SINGLES = ("additionalProperties", "unevaluatedProperties", "additionalItems", "unevaluatedItems", "contains", "not", "if", "then", "else", "propertyNames", "contentSchema")
_GROUPS = ("allOf", "anyOf", "oneOf", "prefixItems")
_SCHEMA_KEYS = set(_MAPS + _SINGLES + _GROUPS) | _TYPES | {
    "$schema", "$id", "$ref", "$anchor", "$dynamicRef", "$dynamicAnchor",
    "$recursiveRef", "$recursiveAnchor", "$vocabulary", "type", "required", "items",
    "enum", "const", "dependencies", "minItems", "maxItems", "uniqueItems",
    "minLength", "maxLength", "pattern", "format", "minimum", "maximum",
    "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minProperties", "maxProperties",
} | _ANNOTATIONS


def _path(path: str, key: Any) -> str:
    if isinstance(key, int):
        return f"{path}[{key}]"
    return f"{path}.{key}"


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


def _type_ok(value: Any, kind: str) -> bool:
    return {
        "object": isinstance(value, dict), "array": isinstance(value, list),
        "string": isinstance(value, str), "boolean": isinstance(value, bool),
        "null": value is None,
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        "integer": isinstance(value, (int, float)) and not isinstance(value, bool)
        and (isinstance(value, int) or value.is_integer()),
    }.get(kind, False)


def _equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    return a == b


def _children(schema: dict) -> list[tuple[str, Any]]:
    children = []
    for key in _MAPS:
        if isinstance(schema.get(key), dict):
            children.extend((f"{key}.{k}", v) for k, v in schema[key].items())
    for key in _SINGLES:
        if key in schema:
            children.append((key, schema[key]))
    for key in _GROUPS:
        if isinstance(schema.get(key), list):
            children.extend((f"{key}[{i}]", v) for i, v in enumerate(schema[key]))
    items = schema.get("items", _MISSING)
    if isinstance(items, list):
        children.extend((f"items[{i}]", v) for i, v in enumerate(items))
    elif items is not _MISSING:
        children.append(("items", items))
    if isinstance(schema.get("dependencies"), dict):
        children.extend((f"dependencies.{k}", v) for k, v in schema["dependencies"].items() if isinstance(v, (dict, bool)))
    return children


def _walk(schema: Any, path: str = "schema"):
    yield path, schema
    if isinstance(schema, dict):
        for key, child in _children(schema):
            yield from _walk(child, _path(path, key))


def _field_schema(value: Any) -> Any:
    if isinstance(value, (dict, bool)):
        return deepcopy(value)
    if isinstance(value, str):
        return {"type": value} if value in _TYPES else {"description": value}
    raise ValueError("unsupported field specification; expected a schema or string")


def _fields_schema(fields: Any) -> dict:
    properties: dict[str, Any] = {}
    required: list[str] = []
    if isinstance(fields, str):
        fields = [s.strip() for s in re.split(r"[,，\n]", fields) if s.strip()]
    if isinstance(fields, dict):
        for key, spec in fields.items():
            if not isinstance(key, str):
                raise ValueError("contract field names must be strings")
            optional = isinstance(spec, dict) and spec.get("required") is False
            normalized = deepcopy(spec)
            if isinstance(normalized, dict) and isinstance(normalized.get("required"), bool):
                normalized.pop("required")
            properties[key] = _field_schema(normalized)
            if not optional:
                required.append(key)
    elif isinstance(fields, list):
        for entry in fields:
            if isinstance(entry, str):
                properties[entry] = {}
                required.append(entry)
            elif isinstance(entry, dict):
                name = entry.get("name", entry.get("field", entry.get("field_name")))
                if isinstance(name, str):
                    spec = {k: deepcopy(v) for k, v in entry.items() if k not in {"name", "field", "field_name", "required"}}
                    properties[name] = _field_schema(spec.get("schema", spec))
                    if entry.get("required", True) is not False:
                        required.append(name)
                else:
                    for key, spec in entry.items():
                        properties[key] = _field_schema(spec)
                        required.append(key)
            else:
                raise ValueError("unsupported contract list entry")
    else:
        raise ValueError("required_fields must be a field list, string, or mapping")
    return {"type": "object", "properties": properties, "required": _unique(required), "additionalProperties": False}


def _contract(case: dict) -> Any:
    contract = case.get("output_contract", {})
    for _ in range(8):
        if not isinstance(contract, dict):
            break
        wrapper = next((k for k in ("schema", "json_schema") if k in contract), None)
        if wrapper is None:
            break
        contract = contract[wrapper]
    if isinstance(contract, bool):
        return contract
    if isinstance(contract, list):
        return _fields_schema(contract)
    if not isinstance(contract, dict):
        raise ValueError("unsupported output_contract format")
    if "fields" in contract and isinstance(contract["fields"], (list, dict)):
        return _fields_schema(contract["fields"])
    if "required_fields" in contract:
        schema = _fields_schema(contract["required_fields"])
        for key, value in contract.items():
            if key != "required_fields" and key in _SCHEMA_KEYS:
                schema[key] = deepcopy(value)
        return schema
    if not contract or any(key in _SCHEMA_KEYS for key in contract):
        return deepcopy(contract)
    return _fields_schema(contract)


def _fallback(value: Any, schema: Any, path: str = "$") -> list[str]:
    if isinstance(schema, bool):
        return [] if schema else [f"{path}: schema forbids any value"]
    if not isinstance(schema, dict):
        return [f"{path}: invalid schema; expected object or boolean"]
    errors = []
    supported = {"type", "properties", "required", "additionalProperties", "items", "enum", "const"}
    for key in schema:
        if key not in supported | _ANNOTATIONS:
            errors.append(f"{path}: unsupported constraint {key!r} without jsonschema>=4")
    kinds = schema.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if not isinstance(kinds, list) or any(k not in _TYPES for k in kinds):
        errors.append(f"{path}: invalid type declaration")
    elif kinds and not any(_type_ok(value, k) for k in kinds):
        errors.append(f"{path}: expected {kinds}, got {type(value).__name__}")
    if "enum" in schema:
        if not isinstance(schema["enum"], list) or not any(_equal(value, x) for x in schema["enum"]):
            errors.append(f"{path}: value not in enum")
    if "const" in schema and not _equal(value, schema["const"]):
        errors.append(f"{path}: value differs from const")
    props = schema.get("properties", {})
    required = schema.get("required", [])
    if not isinstance(props, dict) or not isinstance(required, list) or any(not isinstance(k, str) for k in required):
        return errors + [f"{path}: invalid properties/required declaration"]
    # Inspect unvisited subschemas too: an empty array must not hide unsupported items.
    for child_path, child in _children(schema):
        if child_path.startswith(("properties.", "items", "additionalProperties")):
            errors.extend(e for e in _fallback(None, child, f"{path}.<{child_path}>") if "unsupported" in e or "invalid" in e)
    if isinstance(value, dict):
        errors.extend(f"{_path(path, k)}: required field missing" for k in required if k not in value)
        additional = schema.get("additionalProperties", True)
        for key, child in value.items():
            if key in props:
                errors.extend(_fallback(child, props[key], _path(path, key)))
            elif additional is False:
                errors.append(f"{_path(path, key)}: additional property forbidden")
            elif isinstance(additional, dict):
                errors.extend(_fallback(child, additional, _path(path, key)))
    if isinstance(value, list) and "items" in schema:
        if isinstance(schema["items"], (dict, bool)):
            for i, child in enumerate(value):
                errors.extend(_fallback(child, schema["items"], _path(path, i)))
        else:
            errors.append(f"{path}: unsupported tuple items without jsonschema>=4")
    return _unique(errors)


def check_schema(value: Any, schema: Any) -> list[str]:
    """Return validation errors, including unsupported checks; never retrieve refs."""
    blocked = []
    for path, node in _walk(schema):
        if isinstance(node, dict):
            for key in ("$ref", "$dynamicRef", "$recursiveRef"):
                if key in node and (not isinstance(node[key], str) or not node[key].startswith("#")):
                    blocked.append(f"{path}.{key}: unsupported external reference {node[key]!r}; network/file retrieval disabled")
    if blocked:
        return blocked
    try:
        import jsonschema
    except ImportError:
        return _fallback(value, schema)
    if not hasattr(jsonschema, "Draft202012Validator"):
        return ["$: unsupported jsonschema version; jsonschema>=4 is required"]
    try:
        validator_class = jsonschema.validators.validator_for(schema, default=None)
        if validator_class is None:
            if isinstance(schema, dict) and "$schema" in schema:
                return [f"$: unsupported schema dialect {schema['$schema']!r}"]
            validator_class = jsonschema.Draft202012Validator
        validator_class.check_schema(schema)
        checker = jsonschema.FormatChecker()
        for path, node in _walk(schema):
            if isinstance(node, dict) and "format" in node and node["format"] not in checker.checkers:
                blocked.append(f"{path}: unsupported format {node['format']!r} (checker unavailable)")
        if blocked:
            return blocked
        try:
            from referencing import Registry
            from referencing.exceptions import NoSuchResource

            def deny(uri):
                raise NoSuchResource(ref=uri)

            validator = validator_class(schema, registry=Registry(retrieve=deny), format_checker=checker)
        except (ImportError, TypeError):
            # jsonschema 4.0--4.17: override every remote retrieval, not just HTTP.
            class OfflineResolver(jsonschema.RefResolver):
                def resolve_remote(self, uri):
                    raise ValueError(f"external reference disabled: {uri}")

            validator = validator_class(schema, resolver=OfflineResolver.from_schema(schema), format_checker=checker)
        errors = []
        for error in validator.iter_errors(value):
            path = "$"
            for key in error.absolute_path:
                path = _path(path, key)
            errors.append(f"{path}: {error.message[:600]}")
        return _unique(errors)
    except Exception as exc:
        return [f"$: schema validation failed ({type(exc).__name__}): {str(exc)[:600]}"]


def _reference(ref: str, root: Any) -> Any:
    if not ref.startswith("#"):
        return _MISSING
    fragment = unquote(ref[1:])
    if not fragment:
        return root
    if fragment.startswith("/"):
        node = root
        try:
            for part in fragment[1:].split("/"):
                part = part.replace("~1", "/").replace("~0", "~")
                node = node[int(part)] if isinstance(node, list) else node[part]
            return node
        except (KeyError, IndexError, TypeError, ValueError):
            return _MISSING
    for _, node in _walk(root):
        if isinstance(node, dict) and fragment in (node.get("$anchor"), node.get("$dynamicAnchor")):
            return node
    return _MISSING


def _merge(left: dict, right: dict) -> dict:
    merged = {**left, **right}
    if "properties" in left or "properties" in right:
        props = dict(left.get("properties", {}))
        for key, child in right.get("properties", {}).items():
            props[key] = {"allOf": [props[key], child]} if key in props else child
        merged["properties"] = props
    if "required" in left or "required" in right:
        merged["required"] = _unique(left.get("required", []) + right.get("required", []))
    return merged


def _shape(schema: Any, root: Any, value: Any = _MISSING, seen: tuple = ()) -> Any:
    """Projection view only; the original schema always performs validation."""
    if not isinstance(schema, dict) or id(schema) in seen:
        return schema if isinstance(schema, bool) else {}
    seen += (id(schema),)
    view = {k: v for k, v in schema.items() if k not in {"allOf", "anyOf", "oneOf"}}
    ref = schema.get("$ref")
    if isinstance(ref, str):
        target = _reference(ref, root)
        if target is not _MISSING:
            resolved = _shape(target, root, value, seen)
            if isinstance(resolved, dict):
                view = _merge(resolved, view)
    for child in schema.get("allOf", []):
        child = _shape(child, root, value, seen)
        if isinstance(child, dict):
            view = _merge(view, child)
    for keyword in ("anyOf", "oneOf"):
        alternatives = schema.get(keyword, [])
        if not isinstance(alternatives, list) or not alternatives:
            continue
        views = [_shape(s, root, value, seen) for s in alternatives]
        scores = []
        for branch in views:
            score = 0
            if isinstance(branch, dict):
                kinds = branch.get("type", [])
                kinds = [kinds] if isinstance(kinds, str) else kinds
                if kinds and value is not _MISSING:
                    score += 100 if any(_type_ok(value, k) for k in kinds) else -100
                if "const" in branch and value is not _MISSING:
                    score += 100 if _equal(value, branch["const"]) else -100
                if isinstance(value, dict):
                    for key, prop in branch.get("properties", {}).items():
                        if key in value:
                            score += 1
                            if isinstance(prop, dict) and "const" in prop:
                                score += 100 if _equal(value[key], prop["const"]) else -100
            scores.append(score)
        best = max(scores)
        selected = [s for s, score in zip(views, scores) if score == best]
        for branch in selected:
            if isinstance(branch, dict):
                view = _merge(view, branch)
    return view


_WRAPPERS = {"result", "output", "deliverable", "draft"}


def _envelope(path: str) -> bool:
    return path == "$" or (path.startswith("$.") and all(k in _WRAPPERS for k in path[2:].split(".")))


_STATUS = {"status", "run_status", "state"}
_BODY = {"introduction", "introduction_markdown", "intro", "related_work", "related_work_markdown", "full_text", "combined_full_text", "manuscript", "manuscript_text", "draft"}
_ALIAS_GROUPS = (
    ("introduction", "introduction_markdown", "intro"),
    ("related_work", "related_work_markdown"),
    ("full_text", "combined_full_text", "manuscript"),
    ("research_background", "background"),
    ("related_work_taxonomy", "taxonomy", "related_work_groups"),
    ("research_gaps", "gaps"), ("contributions", "paper_contributions"),
    ("citation_registry", "citations", "bibliography", "references"),
    ("claim_evidence", "claim_evidence_map"),
    ("uncertainty_and_gaps", "uncertainties", "uncertainty"),
    ("changes", "change_log"), ("artifacts", "deliverables"),
    ("evidence_anchors", "evidence"), ("sources", "source_index"),
    ("status", "run_status", "state"),
)


def _contexts(data: dict) -> list[dict]:
    contexts = [data]
    for node in contexts:
        for key in _WRAPPERS:
            child = node.get(key)
            if isinstance(child, dict) and all(child is not x for x in contexts):
                contexts.append(child)
        if len(contexts) > 40:
            break
    return contexts


def _lookup(key: str, contexts: list[dict], case: dict) -> Any:
    if key == "case_id":
        return deepcopy(case["case_id"]) if "case_id" in case else _MISSING
    names = next((group for group in _ALIAS_GROUPS if key in group), (key,))
    names = (key,) + tuple(name for name in names if name != key)
    for name in names:
        for node in contexts:
            if name in node:
                return deepcopy(node[name])
            ms = node.get("manuscript_text")
            if key in _BODY and isinstance(ms, dict) and name in ms:
                return deepcopy(ms[name])
    if key in {"full_text", "combined_full_text", "manuscript", "draft"}:
        intro = _lookup("introduction", contexts, case)
        related = _lookup("related_work", contexts, case)
        texts = [x for x in (intro, related) if isinstance(x, str) and x.strip()]
        if texts:
            return "\n\n".join(texts)
    return _MISSING


def _is_object(schema: Any) -> bool:
    if not isinstance(schema, dict):
        return False
    return schema.get("type") == "object" or "properties" in schema or "required" in schema


def _project(value: Any, schema: Any, root: Any, key: str, path: str,
             contexts: list[dict], case: dict, autofill: bool, notes: list[str], depth: int = 0) -> Any:
    if depth > 64:
        notes.append(f"{path}: projection depth exceeded; original value retained")
        return deepcopy(value) if value is not _MISSING else _MISSING
    shape = _shape(schema, root, value)
    if not isinstance(shape, dict):
        return deepcopy(value) if value is not _MISSING else _MISSING
    props = shape.get("properties", {})
    props = props if isinstance(props, dict) else {}
    object_target = _is_object(shape)
    # Textual sections can be objects, but are never wrapped in arbitrary 'items'.
    if isinstance(value, str) and object_target and key in _BODY:
        text_key = next((k for k in ("text", "markdown") if k in props), None)
        if text_key is None and not props and shape.get("additionalProperties") is not False:
            text_key = "text"
        if text_key:
            value = {text_key: value}
    if isinstance(value, dict) and shape.get("type") == "string" and key in _BODY:
        for text_key in ("text", "markdown"):
            if isinstance(value.get(text_key), str):
                value = value[text_key]
                break
    was_missing = value is _MISSING
    if was_missing and autofill and object_target:
        value = {}
    if isinstance(value, dict):
        # Unconstrained objects preserve their actual payload; closed/typed objects
        # filter recursively and leave unknown required fields absent for reporting.
        patterns = shape.get("patternProperties", {})
        patterns = patterns if isinstance(patterns, dict) else {}
        additional = shape.get("additionalProperties", True)
        result = {}
        targets = list(dict.fromkeys([*value, *props, *shape.get("required", [])]))
        local_contexts = [value] + contexts if autofill else [value]
        for child_key in targets:
            child = value.get(child_key, _MISSING)
            child_schema = props.get(child_key, _MISSING)
            matches = []
            for pattern, sub in patterns.items():
                try:
                    if re.search(pattern, child_key):
                        matches.append(sub)
                except (re.error, TypeError):
                    notes.append(f"{path}: invalid patternProperties expression {pattern!r}")
            if matches:
                schemas = ([child_schema] if child_schema is not _MISSING else []) + matches
                child_schema = {"allOf": schemas}
            if child_schema is _MISSING:
                if additional is False and child_key not in shape.get("required", []):
                    if child is not _MISSING:
                        notes.append(f"{_path(path, child_key)}: extra field removed")
                    continue
                child_schema = additional if isinstance(additional, dict) else {}
            if child is _MISSING and autofill:
                child = _lookup(child_key, local_contexts, case)
            if child_key == "case_id" and "case_id" in case and _envelope(path):
                if child is not _MISSING and not _equal(child, case["case_id"]):
                    notes.append(f"{_path(path, child_key)}: case_id restored from case without coercion")
                child = deepcopy(case["case_id"])
            projected = _project(child, child_schema, root, child_key, _path(path, child_key),
                                 local_contexts, case, autofill, notes, depth + 1)
            if projected is not _MISSING:
                result[child_key] = projected
        return _MISSING if was_missing and not result else result
    if isinstance(value, list):
        result = []
        prefix = shape.get("prefixItems", [])
        items = shape.get("items", {})
        if isinstance(items, list):
            prefix, items = items, shape.get("additionalItems", {})
        for i, child in enumerate(value):
            child_schema = prefix[i] if i < len(prefix) else items
            result.append(_project(child, child_schema, root, key, _path(path, i),
                                   [], case, False, notes, depth + 1))
        return result
    return deepcopy(value) if value is not _MISSING else _MISSING


def _empty(value: Any) -> bool:
    return value is None or value is _MISSING or (isinstance(value, str) and not value.strip()) or value == [] or value == {}


def _required_report(value: Any, schema: Any, root: Any, path: str = "$", depth: int = 0) -> tuple[list[str], list[str]]:
    unmapped, empty = [], []
    if depth > 64:
        return [f"{path}: required-field inspection depth exceeded"], []
    shape = _shape(schema, root, value)
    if not isinstance(shape, dict):
        return unmapped, empty
    if isinstance(value, dict):
        props = shape.get("properties", {})
        for key in shape.get("required", []):
            child_path = _path(path, key)
            if key not in value:
                unmapped.append(child_path)
                empty.append(child_path)
            elif _empty(value[key]):
                empty.append(child_path)
        for key, child in value.items():
            child_schema = props.get(key, shape.get("additionalProperties", {}))
            missing, blanks = _required_report(child, child_schema, root, _path(path, key), depth + 1)
            unmapped.extend(missing)
            empty.extend(blanks)
    elif isinstance(value, list):
        prefix = shape.get("prefixItems", [])
        items = shape.get("items", {})
        if isinstance(items, list):
            prefix, items = items, shape.get("additionalItems", {})
        for i, child in enumerate(value):
            child_schema = prefix[i] if i < len(prefix) else items
            missing, blanks = _required_report(child, child_schema, root, _path(path, i), depth + 1)
            unmapped.extend(missing)
            empty.extend(blanks)
    return _unique(unmapped), _unique(empty)


def _semantic_errors(result: Any, draft: dict, case: dict) -> list[str]:
    errors = []
    contexts = _contexts(draft)
    statuses = [node[k] for node in contexts for k in _STATUS if k in node]
    success = {"success", "succeeded", "complete", "completed", "ok"}

    def status_class(value):
        if isinstance(value, str):
            value = value.casefold()
            if value in success:
                return "success"
            if value in {"partial", "incomplete"}:
                return "partial"
        return value

    def visit(node, path, depth=0):
        if depth > 64:
            errors.append(f"{path}: semantic inspection depth exceeded")
            return
        if isinstance(node, dict):
            for key, child in node.items():
                child_path = _path(path, key)
                if key == "case_id" and _envelope(path) and "case_id" in case and not _equal(child, case["case_id"]):
                    errors.append(f"{child_path}: case_id differs from original case")
                if key in _STATUS and _envelope(path):
                    if statuses and any(not _equal(status_class(child), status_class(s)) for s in statuses):
                        errors.append(f"{child_path}: status differs from semantic draft; refusing status conversion")
                    if isinstance(child, str) and child.lower() in success:
                        if not statuses or any(not isinstance(s, str) or s.lower() not in success for s in statuses):
                            errors.append(f"{child_path}: success is unsupported by draft status; refusing status upgrade")
                visit(child, child_path, depth + 1)
        elif isinstance(node, list):
            for i, child in enumerate(node):
                visit(child, _path(path, i), depth + 1)

    visit(result, "$")
    return errors


def compile_result(draft: dict, case: dict) -> tuple[Any, dict]:
    """Project a candidate and report honestly; never overwrite a published file.

    An explicit contract_result is authoritative for payload fields and is not filled
    from aliases. case_id always comes from case. A success claim additionally needs
    a success status in the semantic draft. Unknown required fields remain unmapped.
    """
    notes: list[str] = []
    if not isinstance(draft, dict) or not isinstance(case, dict):
        return deepcopy(draft), {"schema_errors": ["$: draft and case must be objects"],
                                 "unmapped_fields": [], "empty_required_fields": [], "valid": False}
    direct = "contract_result" in draft
    source = deepcopy(draft["contract_result"]) if direct else deepcopy(draft)
    if not direct:
        source.pop("contract_result", None)
    try:
        schema = _contract(case)
        if not direct and isinstance(source, dict) and "case_id" in case:
            source["case_id"] = deepcopy(case["case_id"])
        candidate = _project(source, schema, schema, "", "$", _contexts(draft), case, not direct, notes)
        if candidate is _MISSING:
            candidate = None
        errors = check_schema(candidate, schema)
        errors.extend(_semantic_errors(candidate, draft, case))
        unmapped, empty = _required_report(candidate, schema, schema)
    except (ValueError, TypeError, RecursionError, AttributeError) as exc:
        candidate = source
        errors = [f"$: contract projection failed ({type(exc).__name__}): {str(exc)[:600]}"]
        unmapped, empty = [], []
    report = {"schema_errors": _unique(errors), "unmapped_fields": unmapped,
              "empty_required_fields": empty, "projection_warnings": _unique(notes),
              "used_contract_result": direct,
              "initialized_partial": isinstance(draft.get("uncertainty_and_gaps"), list) and any(
                  isinstance(x, dict) and x.get("kind") == "partial_progress"
                  for x in draft["uncertainty_and_gaps"]),
              # Empty uncertainty/change arrays and nullable fields can be valid.
              # JSON Schema enforces explicit minimum lengths/counts; expose empty
              # values for editorial inspection without inventing dummy content.
              "valid": not (errors or unmapped)}
    return candidate, report


def initialize(case: dict, reason: str) -> dict:
    """Build honest partial scaffolding, without filling minItems or using defaults.

    Some contracts only permit success and cannot represent partial progress. The
    returned partial candidate will then fail validation; that is intentional.
    """
    draft = {"status": "partial", "manuscript_text": {}, "research_background": {},
             "related_work_taxonomy": [], "research_gaps": [], "contributions": [],
             "citation_registry": [], "claim_evidence": [], "changes": [], "artifacts": [],
             "uncertainty_and_gaps": [{"kind": "partial_progress", "target": "pipeline", "detail": reason}]}
    if "case_id" in case:
        draft["case_id"] = deepcopy(case["case_id"])
    candidate, _ = compile_result(draft, case)
    return candidate if isinstance(candidate, dict) else draft
