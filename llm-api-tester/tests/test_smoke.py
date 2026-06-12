"""Smoke test: spins up the SUT and asserts the pipeline finds the known bugs.

Run with:  pytest -q
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import Config
from src.graph import run_pipeline
from src.llm import LLMClient
from src.spec_loader import load_operations

BASE_URL = "http://127.0.0.1:8001"


@pytest.fixture(scope="module")
def server():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "target_api.app:app", "--port", "8001", "--log-level", "warning"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(50):
        try:
            httpx.get(BASE_URL + "/openapi.json", timeout=1.0)
            break
        except Exception:
            time.sleep(0.3)
    yield
    proc.terminate()


def test_pipeline_detects_bugs(server):
    cfg = Config(mode="mock", max_iterations=1)  # deterministic, no API key needed
    llm = LLMClient(cfg)
    _spec, ops = load_operations("target_api/contract.yaml")
    state = run_pipeline(BASE_URL, ops, cfg=cfg, llm=llm)
    results = state["results"]

    assert len(results) > 0
    failed = [r for r in results if not r.passed]
    # Heuristic mode should surface several contract violations.
    assert len(failed) >= 5

    # Specific landmark bugs must be caught:
    def caught(method, path, scenario):
        return any(
            (not r.passed) and r.case.method == method
            and r.case.path == path and r.case.scenario == scenario
            for r in results
        )

    assert caught("get", "/users/{user_id}", "not_found")        # BUG-01
    assert caught("get", "/items/{item_id}", "server_error")     # BUG-04
    assert caught("get", "/users", "pagination")                 # BUG-08
    assert caught("post", "/items", "constraint_violation")      # BUG-07
