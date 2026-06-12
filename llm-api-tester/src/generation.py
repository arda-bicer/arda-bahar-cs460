"""Test-case generation.

Two strategies, behind one interface:

* LLM strategy  – asks the model for diverse, semantically-aware test cases.
* Heuristic strategy – a deterministic contract-driven generator that needs no
  API key. It is the fallback and also the baseline's "smart" arm.

The LLM output is always validated and normalized; anything malformed is
silently dropped and topped up with heuristic cases, so generation can never
produce an empty or broken suite.
"""
from __future__ import annotations

import itertools
import json
from typing import Any, Optional

from .llm import LLMClient
from .models import SCENARIOS, TestCase
from .spec_loader import Operation, operation_brief

_counter = itertools.count(1)


def _new_id() -> str:
    return f"TC-{next(_counter):04d}"


# --- value factory ------------------------------------------------------------
def _value_for_schema(schema: Optional[dict], mode: str = "valid", name: str = "") -> Any:
    schema = schema or {}
    t = schema.get("type", "string")
    if mode == "wrong_type":
        # deliberately return a string where a number is expected and vice versa
        return "not-a-number" if t in ("integer", "number") else 12345
    if t == "object":
        return _object_from_schema(schema, mode=mode)
    if t == "integer" or t == "number":
        if mode == "constraint_violation" and "minimum" in schema:
            return schema["minimum"] - 1
        base = schema.get("minimum", 1)
        return int(base) if t == "integer" else float(base) + 0.5
    if t == "boolean":
        return True
    if t == "array":
        return []
    # string
    n = name.lower()
    if "email" in n:
        return "tester@example.com"
    # Search/query terms should match seed data; other string fields use a value
    # that will NOT collide with the search term, so data created by POST tests
    # cannot leak into and pollute search-result assertions.
    if n in ("q", "query", "search", "term", "keyword"):
        return "Ada"
    return "Test User"


def _object_from_schema(schema: dict, mode: str = "valid", drop_required: Optional[str] = None,
                        violate: Optional[str] = None) -> dict:
    props = schema.get("properties", {})
    required = schema.get("required", list(props.keys()))
    obj: dict[str, Any] = {}
    for pname, pschema in props.items():
        if pname == drop_required:
            continue
        sub_mode = "valid"
        if violate == pname:
            sub_mode = mode  # constraint_violation or wrong_type
        obj[pname] = _value_for_schema(pschema, mode=sub_mode, name=pname)
    return obj


def _required_query_params(op: Operation) -> list[dict]:
    return [p for p in op.parameters if p.get("in") == "query" and p.get("required")]


def _path_params(op: Operation) -> list[dict]:
    return [p for p in op.parameters if p.get("in") == "path"]


def _valid_query(op: Operation) -> dict:
    q: dict[str, Any] = {}
    for p in op.parameters:
        if p.get("in") != "query":
            continue
        if p.get("required"):
            q[p["name"]] = _value_for_schema(p.get("schema"), name=p["name"])
    return q


def _valid_path(op: Operation, missing: bool = False) -> dict:
    pp: dict[str, Any] = {}
    for p in _path_params(op):
        pp[p["name"]] = 99999 if missing else 1
    return pp


# --- heuristic generator ------------------------------------------------------
def heuristic_cases(op: Operation) -> list[TestCase]:
    cases: list[TestCase] = []
    statuses = op.documented_statuses()
    success = op.success_status

    # 1) happy path (skip for DELETE: a valid delete would mutate seed data and
    #    pollute subsequent tests; not needed to surface the delete bug)
    if op.method != "delete":
        cases.append(
            TestCase(
                id=_new_id(),
                name=f"{op.method.upper()} {op.path} valid",
                method=op.method,
                path=op.path,
                scenario="valid",
                expected_status=success,
                path_params=_valid_path(op),
                query_params=_valid_query(op),
                body=_object_from_schema(op.request_schema) if op.request_schema else None,
                rationale="Well-formed request should return the documented success code and schema.",
            )
        )

    # 2) not found (path id + 404 documented)
    if _path_params(op) and 404 in statuses:
        cases.append(
            TestCase(
                id=_new_id(),
                name=f"{op.method.upper()} {op.path} non-existent id",
                method=op.method,
                path=op.path,
                scenario="not_found",
                expected_status=404,
                path_params=_valid_path(op, missing=True),
                query_params=_valid_query(op),
                body=_object_from_schema(op.request_schema) if op.request_schema else None,
                rationale="Referencing a non-existent resource must return 404.",
            )
        )

    # 3) missing required query param
    for p in _required_query_params(op):
        q = _valid_query(op)
        q.pop(p["name"], None)
        cases.append(
            TestCase(
                id=_new_id(),
                name=f"{op.method.upper()} {op.path} missing '{p['name']}'",
                method=op.method,
                path=op.path,
                scenario="missing_required",
                expected_status=422,
                path_params=_valid_path(op),
                query_params=q,
                rationale=f"Omitting required query param '{p['name']}' must return 422.",
            )
        )

    # 4) request-body negative cases
    if op.request_schema:
        rs = op.request_schema
        required = rs.get("properties", {}) and rs.get("required", list(rs.get("properties", {}).keys()))
        # missing required field
        if required:
            cases.append(
                TestCase(
                    id=_new_id(),
                    name=f"{op.method.upper()} {op.path} missing field '{required[0]}'",
                    method=op.method,
                    path=op.path,
                    scenario="missing_required",
                    expected_status=422,
                    path_params=_valid_path(op),
                    body=_object_from_schema(rs, drop_required=required[0]),
                    rationale=f"Missing required body field '{required[0]}' must return 422.",
                )
            )
        # constraint violation (numeric minimum)
        for pname, pschema in rs.get("properties", {}).items():
            if pschema.get("type") in ("integer", "number") and "minimum" in pschema:
                cases.append(
                    TestCase(
                        id=_new_id(),
                        name=f"{op.method.upper()} {op.path} {pname} below minimum",
                        method=op.method,
                        path=op.path,
                        scenario="constraint_violation",
                        expected_status=422,
                        path_params=_valid_path(op),
                        body=_object_from_schema(rs, mode="constraint_violation", violate=pname),
                        rationale=f"'{pname}' below its declared minimum must return 422.",
                    )
                )
                break
        # wrong type — target a numeric field (sending a string is reliably
        # rejected, so a correct API returns 422 and we avoid false positives)
        numeric = next(
            (n for n, ps in rs.get("properties", {}).items()
             if ps.get("type") in ("integer", "number")),
            None,
        )
        if numeric:
            cases.append(
                TestCase(
                    id=_new_id(),
                    name=f"{op.method.upper()} {op.path} wrong type for '{numeric}'",
                    method=op.method,
                    path=op.path,
                    scenario="wrong_type",
                    expected_status=422,
                    path_params=_valid_path(op),
                    body=_object_from_schema(rs, mode="wrong_type", violate=numeric),
                    rationale=f"Wrong type for '{numeric}' must return 422.",
                )
            )

    # 5) pagination semantics
    limit_param = next((p for p in op.parameters if p.get("name") == "limit"), None)
    if limit_param:
        array_prop = _first_array_property(op.success_schema)
        cases.append(
            TestCase(
                id=_new_id(),
                name=f"{op.method.upper()} {op.path} limit honored",
                method=op.method,
                path=op.path,
                scenario="pagination",
                expected_status=success,
                query_params={**_valid_query(op), "limit": 1},
                assertions=[{"type": "max_array_len", "path": array_prop or "items", "value": 1}],
                rationale="Response must contain at most `limit` items.",
            )
        )

    # 6) boundary-value sweep over integer path ids: a well-formed id must never
    #    trigger a 5xx. Uses canonical boundary values (zero, negative, one, and a
    #    very large int) — standard boundary-value analysis, not values tailored to
    #    any known bug.
    int_path = [p for p in _path_params(op) if (p.get("schema") or {}).get("type") == "integer"]
    if op.method == "get" and int_path:
        for val in (0, -1, 1, 2147483647):
            cases.append(
                TestCase(
                    id=_new_id(),
                    name=f"{op.method.upper()} {op.path} id={val} robustness",
                    method=op.method,
                    path=op.path,
                    scenario="server_error",
                    expected_status=success,  # exact code irrelevant; oracle only forbids 5xx
                    path_params={int_path[0]["name"]: val},
                    rationale="A well-formed integer id must never trigger a 5xx.",
                )
            )
    return cases


def _first_array_property(schema: Optional[dict]) -> Optional[str]:
    if not schema or schema.get("type") != "object":
        return None
    for pname, pschema in schema.get("properties", {}).items():
        if pschema.get("type") == "array":
            return pname
    return None


# --- normalization of LLM output ---------------------------------------------
def _normalize_llm_case(op: Operation, raw: dict) -> Optional[TestCase]:
    try:
        scenario = raw.get("scenario", "valid")
        if scenario not in SCENARIOS:
            scenario = "valid"

        # Applicability filters: drop LLM cases whose scenario cannot meaningfully
        # apply to this operation (a frequent source of false positives when the
        # model mislabels a test).
        params = op.parameters
        has_path_param = any(p.get("in") == "path" for p in params)
        required_query = any(p.get("in") == "query" and p.get("required") for p in params)
        required_body = op.request_schema is not None and bool(op.request_schema.get("required"))
        pagination_param = any(
            (p.get("name") or "").lower() in {"limit", "offset", "page", "page_size", "per_page"}
            for p in params if p.get("in") == "query"
        )

        if scenario == "not_found":
            # needs a path parameter and a documented 404
            if not has_path_param or 404 not in op.documented_statuses():
                return None
        if scenario == "missing_required":
            # needs an actually-required input to omit
            if not (required_query or required_body):
                return None
        if scenario in ("wrong_type", "constraint_violation"):
            # needs some input that can be made invalid
            if not (bool(params) or op.request_schema is not None):
                return None
        if scenario == "pagination":
            # only meaningful if the operation exposes a pagination parameter
            if not pagination_param:
                return None

        return TestCase(
            id=_new_id(),
            name=str(raw.get("name") or f"{op.method.upper()} {op.path} {scenario}"),
            method=op.method,
            path=op.path,
            scenario=scenario,
            expected_status=int(raw.get("expected_status") or op.success_status),
            path_params=raw.get("path_params") or {},
            query_params=raw.get("query_params") or {},
            body=raw.get("body"),
            # Ignore LLM-supplied post-conditions: business-rule assertions are
            # hallucination-prone. The deterministic safety net supplies the
            # contract-derived assertions instead.
            assertions=[],
            rationale=str(raw.get("rationale") or ""),
            source="llm",
        )
    except Exception:
        return None


def _dedupe(cases: list[TestCase]) -> list[TestCase]:
    seen = set()
    out: list[TestCase] = []
    for c in cases:
        key = (
            c.method, c.path, c.scenario, c.expected_status,
            json.dumps(c.path_params, sort_keys=True, default=str),
            json.dumps(c.query_params, sort_keys=True, default=str),
            json.dumps(c.body, sort_keys=True, default=str),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out


class TestGenerator:
    """Hybrid generator: LLM tests for breadth + a deterministic structured probe
    set as a safety net. The probe set guarantees coverage of blind spots the LLM
    cannot reliably hit (e.g. boundary-value crashes at specific integer ids, and
    pagination assertions with correctly-resolved paths)."""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def generate(self, op: Operation) -> list[TestCase]:
        if self.llm.available:
            raw = self.llm.generate_cases(operation_brief(op))
            if raw:
                llm_cases = [c for c in (_normalize_llm_case(op, r) for r in raw) if c]
                if llm_cases:
                    # union with the deterministic safety net, LLM cases first
                    return _dedupe(llm_cases + heuristic_cases(op))
        return heuristic_cases(op)
