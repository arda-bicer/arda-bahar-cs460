"""Typed data models shared across the pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# Scenario tags describe *why* a test case exists. They are used both for
# generation strategy and for mapping detected failures back to ground-truth
# bugs in the experiment.
SCENARIOS = [
    "valid",                # well-formed request, expect success
    "not_found",            # reference a non-existent resource, expect 404
    "missing_required",     # omit a required param/field, expect 422
    "wrong_type",           # send wrong type, expect 422
    "constraint_violation", # violate a schema constraint (e.g. age<0), expect 422
    "pagination",           # exercise paging semantics (assertion based)
    "server_error",         # a request that must never 5xx
]


@dataclass
class TestCase:
    """A single executable API test."""
    id: str
    name: str
    method: str
    path: str                                  # may contain {placeholders}
    scenario: str
    expected_status: int
    path_params: dict[str, Any] = field(default_factory=dict)
    query_params: dict[str, Any] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    body: Optional[Any] = None
    # Declarative post-conditions on the response body, e.g.
    # {"type": "max_array_len", "path": "users", "value": 1}
    assertions: list[dict] = field(default_factory=list)
    rationale: str = ""
    source: str = "heuristic"                   # "llm" or "heuristic"

    @property
    def concrete_path(self) -> str:
        p = self.path
        for k, v in self.path_params.items():
            p = p.replace("{" + k + "}", str(v))
        return p


@dataclass
class TestResult:
    """Outcome of executing a TestCase against the SUT."""
    case: TestCase
    status_code: Optional[int]
    response_body: Any
    latency_ms: float
    passed: bool
    violations: list[str] = field(default_factory=list)
    transport_error: Optional[str] = None


@dataclass
class DebugInsight:
    """LLM (or heuristic) root-cause analysis for a failing test."""
    case_id: str
    endpoint: str
    severity: str           # low | medium | high
    hypothesis: str
    suggested_fix: str
