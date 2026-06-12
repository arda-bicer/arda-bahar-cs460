"""Render pipeline results into a Markdown report."""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from .models import DebugInsight, TestResult


def _summary(results: list[TestResult]) -> dict:
    total = len(results)
    failed = [r for r in results if not r.passed]
    by_endpoint: dict[str, list[TestResult]] = {}
    for r in results:
        by_endpoint.setdefault(f"{r.case.method.upper()} {r.case.path}", []).append(r)
    return {
        "total": total,
        "passed": total - len(failed),
        "failed": len(failed),
        "endpoints": len(by_endpoint),
        "by_endpoint": by_endpoint,
    }


def build_markdown(results: list[TestResult], insights: list[DebugInsight], *, mode: str) -> str:
    s = _summary(results)
    insights_by_case = {i.case_id: i for i in insights}
    lines: list[str] = []
    a = lines.append

    a("# LLM-Based API Test Report")
    a("")
    a(f"_Generated: {datetime.now().isoformat(timespec='seconds')}  |  Generation mode: **{mode}**_")
    a("")
    a("## Summary")
    a("")
    a(f"- Endpoints exercised: **{s['endpoints']}**")
    a(f"- Test cases executed: **{s['total']}**")
    a(f"- Passed: **{s['passed']}**")
    a(f"- Failed (contract violations): **{s['failed']}**")
    a("")

    a("## Failures & Root-Cause Analysis")
    a("")
    failures = [r for r in results if not r.passed]
    if not failures:
        a("No contract violations detected. 🎉")
    for r in failures:
        c = r.case
        a(f"### ❌ {c.id} — {c.name}")
        a("")
        a(f"- **Endpoint:** `{c.method.upper()} {c.concrete_path}`")
        if c.query_params:
            a(f"- **Query:** `{c.query_params}`")
        if c.body is not None:
            a(f"- **Body:** `{c.body}`")
        a(f"- **Scenario:** {c.scenario}  |  **Source:** {c.source}")
        a(f"- **Expected status:** {c.expected_status}  |  **Actual:** {r.status_code}")
        a(f"- **Violations:**")
        for v in r.violations:
            a(f"  - {v}")
        ins = insights_by_case.get(c.id)
        if ins:
            a(f"- **Severity:** {ins.severity}")
            a(f"- **Likely cause:** {ins.hypothesis}")
            a(f"- **Suggested fix:** {ins.suggested_fix}")
        a("")

    a("## All Test Cases")
    a("")
    a("| ID | Endpoint | Scenario | Source | Expected | Actual | Result |")
    a("|----|----------|----------|--------|----------|--------|--------|")
    for r in results:
        c = r.case
        status = "✅ pass" if r.passed else "❌ fail"
        a(f"| {c.id} | `{c.method.upper()} {c.path}` | {c.scenario} | {c.source} | "
          f"{c.expected_status} | {r.status_code} | {status} |")
    a("")
    return "\n".join(lines)


def write_report(path: str, results: list[TestResult], insights: list[DebugInsight], *, mode: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(build_markdown(results, insights, mode=mode))
