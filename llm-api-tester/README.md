# LLM-Based Automated Testing of REST APIs

An agentic system that **automatically tests a REST API for bugs** using an LLM.
Given an OpenAPI contract, an LLM agent (orchestrated with **LangGraph**)
generates diverse test cases, executes them against the running service, judges
each response against the contract, performs **root-cause analysis** on failures,
and **refines** its tests in a feedback loop. Built for the *Automated Debugging*
term project — topic: *Using LLMs for automated testing of APIs*.

---

## 1. Problem

Manual API testing is slow and misses edge cases; naive fuzzers find crashes but
miss *semantic* contract violations (wrong status codes, missing validation,
ignored pagination). We ask: **can an LLM generate higher-value API tests and
explain the failures it finds?** To measure this rigorously we test a service
with a **known, documented set of injected bugs** (ground truth) and report the
detection rate.

## 2. Approach (the agent)

A **LangGraph** state machine with a real feedback cycle:

```
generate ─▶ execute ─▶ analyze ─▶ debug ─▶ refine ─┐
              ▲                                      │
              └──────────────── (loop) ◀────────────┘   (bounded by max_iterations)
```

- **generate** — for each operation the LLM proposes test cases covering happy
  path, missing/invalid inputs, constraint violations, non-existent resources,
  robustness, and business rules (pagination). Falls back to a deterministic
  heuristic generator when no API key is set.
- **execute** — fires the HTTP requests (`httpx`).
- **analyze** — a **deterministic oracle** decides pass/fail by checking the
  response against the *intended* OpenAPI contract (status code, JSON-Schema
  conformance, and declarative assertions). The oracle is deterministic on
  purpose so results are reproducible and not subject to LLM flakiness — the LLM
  adds value in *generation* and *explanation*, not in grading.
- **debug** — for each failure the LLM produces a root-cause hypothesis,
  severity, and a concrete suggested fix (heuristic templates as fallback).
- **refine** — failures seed targeted follow-up tests in the next iteration.

Why an LLM at all? The model contributes (a) semantic, description-aware test
ideas a schema-only fuzzer won't generate, and (b) human-readable debugging
explanations. The oracle stays deterministic for trustworthy metrics.

## 3. Technologies

Python · **LangGraph** (agent graph) · **LangChain** + `langchain-openai`
(LLM calls) · **FastAPI** + uvicorn (the service under test) · **httpx**
(execution) · **jsonschema** (oracle) · **PyYAML** (contract) · **Schemathesis**
(optional comparison baseline) · pytest (smoke test).

## 4. Project layout

```
llm-api-tester/
├── target_api/          # System Under Test (SUT)
│   ├── app.py           #   buggy FastAPI service
│   ├── contract.yaml    #   the INTENDED OpenAPI contract (oracle source of truth)
│   └── BUGS.md          #   the 8 injected bugs = ground truth
├── src/
│   ├── spec_loader.py   # parse + $ref-resolve the contract -> Operations
│   ├── generation.py    # LLM + heuristic test-case generators
│   ├── runner.py        # HTTP executor + deterministic conformance oracle
│   ├── llm.py           # LLM wrapper (graceful no-key fallback)
│   ├── nodes.py         # LangGraph nodes + pipeline state
│   ├── graph.py         # graph assembly + run_pipeline()
│   ├── report.py        # Markdown report
│   └── main.py          # CLI
├── experiments/
│   └── run_experiment.py# detection-rate, coverage, baseline comparison
└── tests/test_smoke.py  # spins up SUT, asserts known bugs are found
```

## 5. Setup

```bash
cd llm-api-tester
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env       # optional: add OPENAI_API_KEY to enable real LLM mode
```

Without a key the system runs in **heuristic mode** automatically, so the whole
pipeline, demo, and experiment work end-to-end with zero configuration.

## 6. Run the demo (end-to-end)

One command — starts the SUT, runs the agent, runs the baseline, writes results:

```bash
python -m experiments.run_experiment      # or: ./run_demo.sh  /  run_demo.bat
```

Outputs land in `experiments/out/`:
- `metrics.md` — headline numbers + per-bug LLM-vs-baseline table,
- `report.md` — every test case, failures, and root-cause analysis,
- `results.json` — machine-readable results.

Run just the tester against an already-running API:

```bash
uvicorn target_api.app:app --port 8000          # terminal 1
python -m src.main --base-url http://127.0.0.1:8000 \
                   --spec target_api/contract.yaml \
                   --report out/report.md          # terminal 2
```

Smoke test:

```bash
pytest -q
```

## 7. Experiments & expected results

The SUT has **8 injected bugs** (`target_api/BUGS.md`). We compare the LLM/agent
tester against a schema-aware **random-fuzzing baseline** (and, if installed, the
**Schemathesis** property-based fuzzer). Metrics: per-bug detection rate,
endpoint coverage, total tests, and false positives.

Expected outcome (heuristic mode): the agent detects **8/8** bugs with **0 false
positives**, while the random baseline detects only the bugs that surface as an
*undocumented status on an endpoint it happens to hit* — it cannot find the
not-found, pagination, missing-required, or crash-on-specific-input bugs. This is
the core finding: contract-aware, semantically-targeted generation beats blind
fuzzing on *semantic* defects. (With an OpenAI key, LLM mode produces a larger,
more varied suite and natural-language root-cause analysis for each failure.)

Schemathesis, when run, tests the implementation's **own auto-generated** schema
— which is itself missing the intended constraints — so it mainly catches the
5xx crash and misses the contract-semantic bugs; this is discussed in
`metrics.md`.

## 8. Generalization

The tester is contract-driven, so it works on any OpenAPI service: pass a URL to
a live `openapi.json` (e.g. the Swagger Petstore) via `--spec` and `--base-url`.

## 9. Limitations & future work

- Oracle currently checks status + schema + simple declarative assertions; could
  add stateful/sequence testing (create→get→delete) and auth flows.
- Add coverage instrumentation on the SUT for code-coverage (not just endpoint)
  metrics.
- Let the LLM mutate prior failing inputs (LLM-guided fuzzing) in `refine`.
- Multi-agent setup (generator vs. critic) with AutoGen.
```
