"""LangGraph node functions and shared pipeline state."""
from __future__ import annotations

import json
from typing import Any, Optional, TypedDict

from .generation import TestGenerator, _new_id
from .llm import LLMClient
from .models import DebugInsight, TestCase, TestResult
from .runner import judge, run_case
from .spec_loader import Operation, operation_brief


class PipelineState(TypedDict, total=False):
    base_url: str
    ops: list                       # list[Operation]
    ops_by_key: dict                # (method, path) -> Operation
    generator: Any                  # TestGenerator
    llm: Any                        # LLMClient
    timeout: float
    max_iterations: int
    iteration: int
    pending: list                   # list[TestCase] current batch
    batch_results: list             # list[TestResult] current batch
    results: list                   # list[TestResult] all judged
    insights: list                  # list[DebugInsight]


# --- nodes -------------------------------------------------------------------
def generate_node(state: PipelineState) -> PipelineState:
    gen: TestGenerator = state["generator"]
    pending: list[TestCase] = []
    for op in state["ops"]:
        pending.extend(gen.generate(op))
    _mode = "LLM + structured safety net" if state["llm"].available else "heuristic"
    print(f"[generate] produced {len(pending)} test cases ({_mode})")
    return {"pending": pending, "iteration": 0, "results": [], "insights": []}


def execute_node(state: PipelineState) -> PipelineState:
    base_url = state["base_url"]
    timeout = state.get("timeout", 10.0)
    batch = [run_case(c, base_url, timeout) for c in state["pending"]]
    print(f"[execute] ran {len(batch)} requests (iteration {state['iteration']})")
    return {"batch_results": batch}


def analyze_node(state: PipelineState) -> PipelineState:
    ops_by_key = state["ops_by_key"]
    judged: list[TestResult] = []
    for r in state["batch_results"]:
        op = ops_by_key.get((r.case.method, r.case.path))
        judged.append(judge(r, op))
    results = list(state.get("results", [])) + judged
    failed = sum(1 for r in judged if not r.passed)
    print(f"[analyze] {failed}/{len(judged)} failed in this batch")
    return {"batch_results": judged, "results": results}


def _heuristic_insight(result: TestResult, op: Optional[Operation]) -> DebugInsight:
    case = result.case
    endpoint = f"{case.method.upper()} {case.path}"
    sev = "medium"
    hypo = "; ".join(result.violations) or "Response did not match the contract."
    fix = "Align the handler with the contract."
    s = case.scenario
    if any("server error" in v for v in result.violations):
        sev, fix = "high", "Add input handling / guard against the unhandled exception before it propagates as a 5xx."
        hypo = "An unhandled exception in the handler produced a 5xx for a well-formed request."
    elif s == "constraint_violation":
        sev, fix = "high", "Enforce the declared schema constraint (e.g. add a validator / use a constrained field type) so invalid input is rejected with 422."
        hypo = "The endpoint accepts input that violates a declared schema constraint instead of returning 422."
    elif s == "missing_required":
        sev, fix = "high", "Mark the parameter/field as required so missing input returns 422."
        hypo = "A required input is treated as optional; missing input is accepted instead of returning 422."
    elif s == "not_found":
        sev, fix = "medium", "Look up the resource and return 404 when it does not exist."
        hypo = "The handler does not check resource existence and returns success for a missing resource."
    elif s == "pagination":
        sev, fix = "medium", "Apply the `limit` parameter when slicing the result set."
        hypo = "The pagination parameter is ignored; the full collection is returned."
    elif s == "valid" and any("status mismatch" in v for v in result.violations):
        sev, fix = "low", "Return the success status code documented in the contract (e.g. 201 for creation)."
        hypo = "The success status code does not match the contract."
    return DebugInsight(case_id=case.id, endpoint=endpoint, severity=sev, hypothesis=hypo, suggested_fix=fix)


def debug_node(state: PipelineState) -> PipelineState:
    llm: LLMClient = state["llm"]
    ops_by_key = state["ops_by_key"]
    insights = list(state.get("insights", []))
    new_failures = [r for r in state["batch_results"] if not r.passed]
    for r in new_failures:
        op = ops_by_key.get((r.case.method, r.case.path))
        insight: Optional[DebugInsight] = None
        if llm.available:
            ctx = json.dumps(
                {
                    "request": {
                        "method": r.case.method.upper(),
                        "path": r.case.concrete_path,
                        "query": r.case.query_params,
                        "body": r.case.body,
                    },
                    "expected_status": r.case.expected_status,
                    "actual_status": r.status_code,
                    "actual_body": r.response_body,
                    "violations": r.violations,
                    "contract": operation_brief(op) if op else None,
                },
                default=str,
            )
            data = llm.explain_failure(ctx)
            if data:
                insight = DebugInsight(
                    case_id=r.case.id,
                    endpoint=f"{r.case.method.upper()} {r.case.path}",
                    severity=str(data.get("severity", "medium")),
                    hypothesis=str(data.get("hypothesis", "")),
                    suggested_fix=str(data.get("suggested_fix", "")),
                )
        if insight is None:
            insight = _heuristic_insight(r, op)
        insights.append(insight)
    print(f"[debug] produced {len(new_failures)} root-cause insights")
    return {"insights": insights}


def refine_node(state: PipelineState) -> PipelineState:
    """Feedback loop: derive targeted follow-up tests from this batch's failures."""
    seen_keys = set()
    follow_ups: list[TestCase] = []
    for r in state["batch_results"]:
        if r.passed:
            continue
        c = r.case
        key = (c.method, c.path, c.scenario)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        variant: Optional[TestCase] = None
        if c.scenario == "not_found":
            pp = dict(c.path_params)
            for k in pp:
                pp[k] = 88888
            variant = TestCase(_new_id(), f"{c.name} (variant)", c.method, c.path,
                               "not_found", 404, path_params=pp, query_params=c.query_params,
                               rationale="Confirm 404 behavior with a different non-existent id.",
                               source="refine")
        elif c.scenario == "pagination":
            variant = TestCase(_new_id(), f"{c.name} (variant limit=2)", c.method, c.path,
                               "pagination", c.expected_status,
                               query_params={**c.query_params, "limit": 2},
                               assertions=[{"type": "max_array_len",
                                            "path": c.assertions[0]["path"] if c.assertions else "items",
                                            "value": 2}],
                               rationale="Re-check pagination with a different limit.",
                               source="refine")
        elif c.scenario == "constraint_violation" and c.body:
            body = json.loads(json.dumps(c.body))
            for k, v in body.items():
                if isinstance(v, (int, float)):
                    body[k] = -999
            variant = TestCase(_new_id(), f"{c.name} (variant)", c.method, c.path,
                               "constraint_violation", 422, body=body,
                               path_params=c.path_params,
                               rationale="Confirm constraint enforcement with a more extreme value.",
                               source="refine")
        if variant is not None and len(follow_ups) < 5:
            follow_ups.append(variant)

    iteration = state["iteration"] + 1
    if follow_ups:
        print(f"[refine] generated {len(follow_ups)} follow-up tests for iteration {iteration}")
    return {"pending": follow_ups, "iteration": iteration}


def should_continue(state: PipelineState) -> str:
    if state["pending"] and state["iteration"] < state["max_iterations"]:
        return "continue"
    return "end"
