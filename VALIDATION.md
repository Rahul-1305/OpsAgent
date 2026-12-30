# Validation report

The release was tested locally using Python 3.12, FastAPI, SQLite, real MCP stdio subprocesses, and a Node JavaScript syntax check.

| Check | Result | Scope |
|---|---|---|
| Automated unittest suite | 29/29 passed | MCP integration, auth, schema, concurrency, TTL, policy, audit, provider contract |
| Synthetic rules evaluation | 6/6 passed | Actual MCP calls and pre-approval state unchanged; included fixtures are in-sample |
| HTTP smoke | Passed | Real Uvicorn server, dashboard HTML, seed, triage, approve, idempotence, audit |
| JavaScript syntax | Passed | Node parses dashboard.js; not browser end-to-end |
| Real Ollama inference | Not run | Provider contract tested with a double; model quality not measured |
| Docker and public deployment | Not run | Configuration supplied, not runtime verified |
| GitHub Actions | Workflow supplied | Check live Actions tab after publication |

Regenerate using `python -m unittest discover -v`, `python evaluate.py > evaluation-report.json`, `python smoke.py` and `node --check dashboard.js`. Latencies in the JSON are one local run and depend on hardware/process startup. Do not market the 6/6 as real-world incident accuracy or LLM performance.
