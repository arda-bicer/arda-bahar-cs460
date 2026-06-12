"""Execute test cases against the SUT and judge them against the contract.

The oracle is deterministic on purpose: the LLM is responsible for *generating*
diverse, semantically-aware tests, but pass/fail is decided by spec conformance
so results are reproducible and not subject to LLM flakiness.
"""
from __future__ import annotations

import time
from typing import Any, Optional

import httpx
from jsonschema import Draft7Validator

from .models import TestCase, TestResult
from .spec_loader import Operation


def run_case(case: TestCase, base_url: str, timeout: float = 10.0) -> TestResult:
    url = base_url.rstrip("/") + case.concrete_path
    start = time.perf_counter()
    try:
        resp = httpx.request(
            case.method.upper(),
            url,
            params=case.query_params or None,
            json=case.body if case.body is not None else None,
            headers=case.headers or None,
            timeout=timeout,
        )
        latency = (time.perf_counter() - start) * 1000
        try:
            body: Any = resp.json()
        except Exception:
            body = resp.text
        return TestResult(
            case=case,
            status_code=resp.status_code,
            response_body=body,
            latency_ms=latency,
            passed=False,  # decided by judge()
        )
    except Exception as exc:
        latency = (time.perf_counter() - start) * 1000
        return TestResult(
            case=case,
            status_code=None,
            response_body=None,
            latency_ms=latency,
            passed=False,
            transport_error=str(exc),
        )


def _get_path(body: Any, dotted: str) -> Any:
    cur = body
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _check_assertion(body: Any, assertion: dict) -> Optional[str]:
    atype = assertion.get("type")
    path = assertion.get("path") or ""
    if atype == "max_array_len":
        # Skip assertions whose path can't be resolved to an array (e.g. an
        # LLM produced an empty/incorrect path) — a tooling artifact, not a
        # contract violation.
        if not path:
            return None
        arr = _get_path(body, path)
        if not isinstance(arr, list):
            return None
        if len(arr) > assertion.get("value", 0):
            return (
                f"assertion max_array_len failed: '{path}' has "
                f"{len(arr)} items, expected <= {assertion.get('value')}"
            )
    elif atype == "non_null":
        if path and _get_path(body, path) is None:
            return f"assertion non_null failed: '{path}' is null"
    return None


# Negative-input scenarios: the API behaves correctly as long as it *rejects*
# the bad input with some client error. We deliberately do NOT require a specific
# 4xx code (404 vs 422 vs 400 is an implementation detail and a notorious source
# of brittle, false-positive API tests). A bug is only flagged when invalid input
# is accepted (2xx) or crashes the server (5xx).
NEGATIVE_INPUT_SCENARIOS = {"missing_required", "wrong_type", "constraint_violation"}


def judge(result: TestResult, op: Optional[Operation]) -> TestResult:
    case = result.case
    violations: list[str] = []

    if result.transport_error:
        result.violations = [f"transport error: {result.transport_error}"]
        result.passed = False
        return result

    status = result.status_code or 0

    # Universal rule: a request must never yield a server error.
    if status >= 500:
        violations.append(f"server error: received {status} (5xx must never happen)")
        result.violations = violations
        result.passed = False
        return result

    if case.scenario == "server_error":
        # The only requirement is "no 5xx"; already checked above.
        result.violations = []
        result.passed = True
        return result

    if case.scenario in NEGATIVE_INPUT_SCENARIOS:
        # Correct behavior = reject with any 4xx. Accepting bad input (2xx) is the bug.
        if not (400 <= status < 500):
            violations.append(
                f"invalid input was not rejected: expected a 4xx client error, got {status}"
            )
        result.violations = violations
        result.passed = not violations
        return result

    if case.scenario == "not_found":
        # Referencing a non-existent resource must return 404.
        if status != 404:
            violations.append(f"expected 404 for a non-existent resource, got {status}")
        result.violations = violations
        result.passed = not violations
        return result

    # Positive scenarios (valid, pagination): exact status + schema + assertions.
    if status != case.expected_status:
        violations.append(f"status mismatch: expected {case.expected_status}, got {status}")

    if (
        op is not None
        and 200 <= status < 300
        and op.success_schema
    ):
        errs = sorted(Draft7Validator(op.success_schema).iter_errors(result.response_body), key=str)
        for e in errs[:3]:
            loc = "/".join(str(p) for p in e.path) or "<root>"
            violations.append(f"schema violation at '{loc}': {e.message}")

    for assertion in case.assertions:
        msg = _check_assertion(result.response_body, assertion)
        if msg:
            violations.append(msg)

    result.violations = violations
    result.passed = not violations
    return result
