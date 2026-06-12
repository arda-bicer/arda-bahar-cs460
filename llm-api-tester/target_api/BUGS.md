# Injected Bugs — Ground Truth

The service under test (`app.py`) deviates from its contract (`contract.yaml`) in
the following known ways. The experiment harness (`experiments/run_experiment.py`)
uses this list as ground truth to compute the tester's **bug-detection rate**.

Each bug is identified by the `(method, path, scenario)` triple that should
expose it.

| ID | Endpoint | Scenario | Contract says | Implementation does | Detection signal |
|----|----------|----------|---------------|---------------------|------------------|
| BUG-01 | `GET /users/{user_id}` | not_found | 404 for unknown id | 200 with `null` body | status mismatch |
| BUG-02 | `POST /users` | constraint_violation | 422 when `age < 0` | 201, accepts negative age | status mismatch |
| BUG-03 | `POST /users` | valid | 201 on creation | 200 on creation | status mismatch |
| BUG-04 | `GET /items/{item_id}` | server_error | 200/404 for any int id | 500 (division-by-zero crash) at boundary `id == 0` | 5xx returned |
| BUG-05 | `DELETE /users/{user_id}` | not_found | 404 for unknown id | 200, reports deleted | status mismatch |
| BUG-06 | `GET /search` | missing_required | 422 when `q` absent | 200 with empty results | status mismatch |
| BUG-07 | `POST /items` | constraint_violation | 422 when `price < 0` | 201, accepts negative price | status mismatch |
| BUG-08 | `GET /users` | pagination | at most `limit` users | ignores `limit`, returns all | assertion (`len(users) <= limit`) |

Notes:
- BUG-01, BUG-05, BUG-06, BUG-04 are *status-contract* defects detectable by a
  spec-conformance oracle.
- BUG-02, BUG-07 are *input-validation* defects (missing constraint enforcement).
- BUG-03 is a *protocol* defect (wrong success code).
- BUG-08 is a *business-logic / semantic* defect that a status-only fuzzer
  typically misses but an LLM reasoning over the contract description can target.
