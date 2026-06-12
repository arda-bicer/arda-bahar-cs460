"""CLI entrypoint: run the LLM-based API tester against a running service.

Examples
--------
    # against the bundled buggy API (start it first; see README)
    python -m src.main --base-url http://127.0.0.1:8000 \
                       --spec target_api/contract.yaml \
                       --report out/report.md
"""
from __future__ import annotations

import argparse
import os
import sys

from .config import load_config
from .graph import run_pipeline
from .llm import LLMClient
from .report import write_report
from .spec_loader import load_operations


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="LLM-based automated API tester")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000",
                        help="Base URL of the running service under test")
    parser.add_argument("--spec", default="target_api/contract.yaml",
                        help="OpenAPI contract: local YAML/JSON file or an http(s) URL")
    parser.add_argument("--report", default="out/report.md", help="Where to write the Markdown report")
    parser.add_argument("--max-iterations", type=int, default=None,
                        help="Override the refine-loop iteration budget")
    args = parser.parse_args(argv)

    cfg = load_config()
    if args.max_iterations is not None:
        cfg.max_iterations = args.max_iterations
    llm = LLMClient(cfg)

    print(f"Loading contract from {args.spec} ...")
    _spec, ops = load_operations(args.spec)
    print(f"Loaded {len(ops)} operations. LLM mode: {'ON' if llm.available else 'OFF (heuristic)'}")

    state = run_pipeline(args.base_url, ops, cfg=cfg, llm=llm)

    results = state["results"]
    insights = state["insights"]
    failed = [r for r in results if not r.passed]

    os.makedirs(os.path.dirname(args.report) or ".", exist_ok=True)
    write_report(args.report, results, insights, mode="LLM" if llm.available else "heuristic")

    print("\n=== RESULT ===")
    print(f"Total: {len(results)}  Passed: {len(results) - len(failed)}  Failed: {len(failed)}")
    print(f"Report written to {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
