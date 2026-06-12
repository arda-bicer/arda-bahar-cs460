# Experiment Results

_Generation mode: **LLM**_

## Headline metrics

- Ground-truth bugs: **8**
- Bugs detected by LLM tester: **8/8** (100%)
- Bugs detected by random baseline: **2/8** (25%)
- Endpoint coverage: **8/8**
- Total test cases: **59**  |  Failing: **22**
- False positives: **5** ['TC-0020', 'TC-0030', 'TC-0056', 'TC-0058', 'TC-0059']

## Per-bug detection: LLM tester vs random baseline

| Bug | Endpoint | Scenario | LLM tester | Random baseline |
|-----|----------|----------|------------|-----------------|
| BUG-01 | `GET /users/{user_id}` | not_found | ✅ | ❌ |
| BUG-02 | `POST /users` | constraint_violation | ✅ | ✅ |
| BUG-03 | `POST /users` | valid | ✅ | ✅ |
| BUG-04 | `GET /items/{item_id}` | server_error | ✅ | ❌ |
| BUG-05 | `DELETE /users/{user_id}` | not_found | ✅ | ❌ |
| BUG-06 | `GET /search` | missing_required | ✅ | ❌ |
| BUG-07 | `POST /items` | constraint_violation | ✅ | ❌ |
| BUG-08 | `GET /users` | pagination | ✅ | ❌ |

_Random baseline issued 64 requests total._

## Optional: Schemathesis baseline

- Ran Schemathesis against the implementation's own OpenAPI.
- Found failures: **True** (failed checks seen: 0, exit 1).
- Note: Schemathesis tests the implementation's *auto-generated* schema, which is itself missing the intended constraints (e.g. age>=0) and 404/required semantics, so it primarily catches crashes (5xx) and cannot detect the contract-semantic bugs that the LLM tester finds by testing against the *intended* contract.
