"""End-to-end experiment: quantify the LLM-based tester against ground truth.

Pipeline:
  1. start the buggy SUT (unless --no-server),
  2. run the LLM/heuristic tester pipeline,
  3. compute bug-detection rate, coverage, false positives,
  4. run a schema-aware random-fuzzing baseline for comparison,
  5. (optional) run Schemathesis if installed,
  6. write experiments/out/results.json and experiments/out/metrics.md.

Run:
    python -m experiments.run_experiment
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import time
from typing import Optional

import httpx

# allow running as a script from repo root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_config
from src.generation import _object_from_schema, _valid_query
from src.graph import run_pipeline
from src.llm import LLMClient
from src.report import write_report
from src.spec_loader import Operation, load_operations

BASE_URL = "http://127.0.0.1:8000"
SPEC = "target_api/contract.yaml"
OUT_DIR = "experiments/out"

# Ground truth: see target_api/BUGS.md
GROUND_TRUTH = [
    {"id": "BUG-01", "method": "get", "path": "/users/{user_id}", "scenario": "not_found"},
    {"id": "BUG-02", "method": "post", "path": "/users", "scenario": "constraint_violation"},
    {"id": "BUG-03", "method": "post", "path": "/users", "scenario": "valid"},
    {"id": "BUG-04", "method": "get", "path": "/items/{item_id}", "scenario": "server_error"},
    {"id": "BUG-05", "method": "delete", "path": "/users/{user_id}", "scenario": "not_found"},
    {"id": "BUG-06", "method": "get", "path": "/search", "scenario": "missing_required"},
    {"id": "BUG-07", "method": "post", "path": "/items", "scenario": "constraint_violation"},
    {"id": "BUG-08", "method": "get", "path": "/users", "scenario": "pagination"},
]
GT_KEYS = {(b["method"], b["path"], b["scenario"]) for b in GROUND_TRUTH}


# --- server management --------------------------------------------------------
def start_server() -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "target_api.app:app", "--port", "8000", "--log-level", "warning"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(50):
        try:
            httpx.get(BASE_URL + "/openapi.json", timeout=1.0)
            return proc
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("SUT failed to start")


# --- baseline: schema-aware random fuzzing -----------------------------------
def baseline_random(ops: list[Operation], budget: int = 8, seed: int = 7):
    rng = random.Random(seed)
    flagged: set[tuple[str, str]] = set()
    total = 0
    for op in ops:
        documented = op.documented_statuses() or {200}
        body = _object_from_schema(op.request_schema) if op.request_schema else None
        for i in range(budget):
            pp = {p["name"]: (i + 1) for p in op.parameters if p.get("in") == "path"}
            qp = _valid_query(op) if rng.random() > 0.5 else {}
            url = BASE_URL + op.path
            for k, v in pp.items():
                url = url.replace("{" + k + "}", str(v))
            try:
                resp = httpx.request(op.method.upper(), url, params=qp or None,
                                     json=body if body is not None else None, timeout=5.0)
                total += 1
                if resp.status_code >= 500 or resp.status_code not in documented:
                    flagged.add((op.method, op.path))
            except Exception:
                total += 1
    return flagged, total


# --- optional Schemathesis ----------------------------------------------------
def _run_schemathesis(args: list[str]) -> subprocess.CompletedProcess:
    # Force UTF-8 so Schemathesis' box-drawing header doesn't crash on Windows
    # consoles using a legacy code page (e.g. cp1254).
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        ["schemathesis", "run", BASE_URL + "/openapi.json", "--no-color", *args],
        capture_output=True, text=True, timeout=180,
        encoding="utf-8", errors="replace", env=env,
    )


def baseline_schemathesis() -> dict:
    # The CLI flag for the example budget changed across Schemathesis versions
    # (--hypothesis-max-examples in 3.x, --max-examples in newer). Try both.
    try:
        proc = _run_schemathesis(["--checks", "all", "--max-examples", "30"])
        if "No such option" in (proc.stderr + proc.stdout):
            proc = _run_schemathesis(["--checks", "all", "--hypothesis-max-examples", "30"])
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        # Usage/config error (exit code 2) means it never really ran.
        if proc.returncode == 2 or "Usage:" in out or "No such option" in out:
            return {"available": False, "note": "schemathesis ran with a CLI/config error",
                    "tail": out.strip()[-500:]}
        # Schemathesis exits 0 when all checks pass, 1 when failures are found.
        failures = len(re.findall(r"\bFAILED\b", out))
        return {"available": True, "return_code": proc.returncode,
                "found_failures": proc.returncode == 1,
                "failed_checks_seen": failures,
                "tail": out.strip()[-800:]}
    except FileNotFoundError:
        return {"available": False, "note": "schemathesis not installed (optional)"}
    except Exception as exc:
        return {"available": False, "note": f"schemathesis run skipped: {exc}"}


# --- metrics ------------------------------------------------------------------
def compute_metrics(results, ops):
    failed = [r for r in results if not r.passed]
    tool_det = {}
    for b in GROUND_TRUTH:
        tool_det[b["id"]] = any(
            (not r.passed)
            and r.case.method == b["method"]
            and r.case.path == b["path"]
            and r.case.scenario == b["scenario"]
            for r in results
        )
    false_pos = [
        r for r in failed
        if (r.case.method, r.case.path, r.case.scenario) not in GT_KEYS
    ]
    endpoints = {(op.method, op.path) for op in ops}
    exercised = {(r.case.method, r.case.path) for r in results}
    return {
        "tool_detection": tool_det,
        "tool_detected_count": sum(tool_det.values()),
        "ground_truth_count": len(GROUND_TRUTH),
        "false_positives": len(false_pos),
        "false_positive_cases": [r.case.id for r in false_pos],
        "endpoint_coverage": f"{len(exercised)}/{len(endpoints)}",
        "total_tests": len(results),
        "failed_tests": len(failed),
    }


def write_metrics_md(path, metrics, baseline_flagged, baseline_total, schemathesis, mode):
    base_det = {b["id"]: ((b["method"], b["path"]) in baseline_flagged) for b in GROUND_TRUTH}
    lines = []
    a = lines.append
    a("# Experiment Results\n")
    a(f"_Generation mode: **{mode}**_\n")
    a("## Headline metrics\n")
    a(f"- Ground-truth bugs: **{metrics['ground_truth_count']}**")
    a(f"- Bugs detected by LLM tester: **{metrics['tool_detected_count']}/{metrics['ground_truth_count']}** "
      f"({100*metrics['tool_detected_count']//metrics['ground_truth_count']}%)")
    a(f"- Bugs detected by random baseline: **{sum(base_det.values())}/{metrics['ground_truth_count']}** "
      f"({100*sum(base_det.values())//metrics['ground_truth_count']}%)")
    a(f"- Endpoint coverage: **{metrics['endpoint_coverage']}**")
    a(f"- Total test cases: **{metrics['total_tests']}**  |  Failing: **{metrics['failed_tests']}**")
    a(f"- False positives: **{metrics['false_positives']}** {metrics['false_positive_cases']}")
    a("")
    a("## Per-bug detection: LLM tester vs random baseline\n")
    a("| Bug | Endpoint | Scenario | LLM tester | Random baseline |")
    a("|-----|----------|----------|------------|-----------------|")
    for b in GROUND_TRUTH:
        t = "✅" if metrics["tool_detection"][b["id"]] else "❌"
        d = "✅" if base_det[b["id"]] else "❌"
        a(f"| {b['id']} | `{b['method'].upper()} {b['path']}` | {b['scenario']} | {t} | {d} |")
    a("")
    a(f"_Random baseline issued {baseline_total} requests total._\n")
    a("## Optional: Schemathesis baseline\n")
    if schemathesis.get("available"):
        a(f"- Ran Schemathesis against the implementation's own OpenAPI.")
        a(f"- Found failures: **{schemathesis['found_failures']}** "
          f"(failed checks seen: {schemathesis['failed_checks_seen']}, exit {schemathesis['return_code']}).")
        a("- Note: Schemathesis tests the implementation's *auto-generated* schema, which is itself "
          "missing the intended constraints (e.g. age>=0) and 404/required semantics, so it primarily "
          "catches crashes (5xx) and cannot detect the contract-semantic bugs that the LLM tester finds "
          "by testing against the *intended* contract.")
    else:
        a(f"- Skipped: {schemathesis.get('note')}")
    a("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


# --- main ---------------------------------------------------------------------
def main(argv=None) -> int:
    no_server = "--no-server" in (argv or sys.argv[1:])
    os.makedirs(OUT_DIR, exist_ok=True)

    cfg = load_config()
    llm = LLMClient(cfg)
    mode = "LLM" if llm.available else "heuristic"

    proc: Optional[subprocess.Popen] = None
    if not no_server:
        print("Starting SUT ...")
        proc = start_server()
    try:
        _spec, ops = load_operations(SPEC)
        print(f"Loaded {len(ops)} operations. Mode: {mode}")

        print("Running LLM-based tester pipeline ...")
        state = run_pipeline(BASE_URL, ops, cfg=cfg, llm=llm)
        results, insights = state["results"], state["insights"]

        write_report(os.path.join(OUT_DIR, "report.md"), results, insights, mode=mode)

        print("Running random-fuzzing baseline ...")
        baseline_flagged, baseline_total = baseline_random(ops)

        print("Trying optional Schemathesis baseline ...")
        schemathesis = baseline_schemathesis()

        metrics = compute_metrics(results, ops)
        write_metrics_md(os.path.join(OUT_DIR, "metrics.md"),
                         metrics, baseline_flagged, baseline_total, schemathesis, mode)

        with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "mode": mode,
                    "metrics": metrics,
                    "baseline_random": {
                        "flagged_endpoints": sorted(f"{m} {p}" for m, p in baseline_flagged),
                        "total_requests": baseline_total,
                        "per_bug": {b["id"]: ((b["method"], b["path"]) in baseline_flagged)
                                    for b in GROUND_TRUTH},
                    },
                    "schemathesis": schemathesis,
                },
                fh, indent=2,
            )

        print("\n=== EXPERIMENT SUMMARY ===")
        print(f"Mode: {mode}")
        print(f"LLM tester detected {metrics['tool_detected_count']}/{metrics['ground_truth_count']} bugs")
        print(f"Random baseline detected "
              f"{sum(((b['method'], b['path']) in baseline_flagged) for b in GROUND_TRUTH)}"
              f"/{metrics['ground_truth_count']} bugs")
        print(f"False positives: {metrics['false_positives']}")
        print(f"Artifacts written to {OUT_DIR}/ (metrics.md, report.md, results.json)")
        return 0
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


if __name__ == "__main__":
    sys.exit(main())
