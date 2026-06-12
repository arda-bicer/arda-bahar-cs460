"""Load an OpenAPI contract and normalize it into a list of Operations.

Accepts either a local YAML/JSON file or an HTTP(S) URL pointing at an
``openapi.json``. All ``$ref``s into ``components/schemas`` are inlined so that
downstream code never has to resolve references.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx
import yaml


@dataclass
class Operation:
    operation_id: str
    method: str                       # lowercase: get/post/delete...
    path: str
    summary: str = ""
    description: str = ""
    parameters: list[dict] = field(default_factory=list)   # each: name, in, required, schema, description
    request_schema: Optional[dict] = None
    request_required: bool = False
    responses: dict[str, dict] = field(default_factory=dict)  # status -> {schema}

    @property
    def success_status(self) -> int:
        codes = sorted(int(c) for c in self.responses if c.isdigit() and c.startswith("2"))
        return codes[0] if codes else 200

    @property
    def success_schema(self) -> Optional[dict]:
        return self.responses.get(str(self.success_status), {}).get("schema")

    def documented_statuses(self) -> set[int]:
        return {int(c) for c in self.responses if c.isdigit()}


def _resolve_refs(node: Any, root: dict) -> Any:
    """Recursively inline $ref pointers (local refs only)."""
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str):
            ref = node["$ref"]
            assert ref.startswith("#/"), f"Only local refs supported, got {ref}"
            target: Any = root
            for part in ref[2:].split("/"):
                target = target[part]
            return _resolve_refs(copy.deepcopy(target), root)
        return {k: _resolve_refs(v, root) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve_refs(v, root) for v in node]
    return node


def _raw_spec(source: str) -> dict:
    if source.startswith("http://") or source.startswith("https://"):
        resp = httpx.get(source, timeout=10.0)
        resp.raise_for_status()
        return resp.json()
    with open(source, "r", encoding="utf-8") as fh:
        text = fh.read()
    # yaml.safe_load also parses JSON
    return yaml.safe_load(text)


def load_operations(source: str) -> tuple[dict, list[Operation]]:
    """Return the (resolved spec dict, list of Operations)."""
    raw = _raw_spec(source)
    spec = _resolve_refs(copy.deepcopy(raw), raw)
    ops: list[Operation] = []
    for path, path_item in (spec.get("paths") or {}).items():
        for method, op in path_item.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            responses: dict[str, dict] = {}
            for status, rdef in (op.get("responses") or {}).items():
                schema = None
                content = (rdef or {}).get("content", {})
                for _ctype, cobj in content.items():
                    if "schema" in cobj:
                        schema = cobj["schema"]
                        break
                responses[str(status)] = {"schema": schema}

            req_schema = None
            req_required = False
            rb = op.get("requestBody")
            if rb:
                req_required = bool(rb.get("required"))
                for _ctype, cobj in (rb.get("content") or {}).items():
                    if "schema" in cobj:
                        req_schema = cobj["schema"]
                        break

            ops.append(
                Operation(
                    operation_id=op.get("operationId") or f"{method}_{path}",
                    method=method.lower(),
                    path=path,
                    summary=op.get("summary", ""),
                    description=op.get("description", ""),
                    parameters=op.get("parameters", []) or [],
                    request_schema=req_schema,
                    request_required=req_required,
                    responses=responses,
                )
            )
    return spec, ops


def operation_brief(op: Operation) -> str:
    """A compact, LLM-friendly description of one operation."""
    return json.dumps(
        {
            "operationId": op.operation_id,
            "method": op.method.upper(),
            "path": op.path,
            "summary": op.summary,
            "parameters": op.parameters,
            "requestBody": op.request_schema,
            "responses": {k: ("schema" if v.get("schema") else "no-body") for k, v in op.responses.items()},
        },
        indent=2,
    )
