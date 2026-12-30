![OpsAgent cover](opsagent-cover.png)

# OpsAgent 2.0 — Governed incident triage agent

**Agentic AI · Model Context Protocol · Human-in-the-loop · LLM safety · FastAPI**

OpsAgent simulates an engineering team's incident response workflow. A real MCP client discovers and calls a separate read-only MCP server, gathers incident/runbook/telemetry evidence, and requests an explicit human decision before updating a synthetic incident record. The optional Ollama planner returns structured, policy-validated proposals; the default rules mode works offline without an API key.

[Project overview (PDF)](OpsAgent_Project_Overview.pdf) · [Architecture](ARCHITECTURE.md) · [Demo](DEMO.md) · [Validation](VALIDATION.md) · [Interview guide](INTERVIEW_GUIDE.md)

## What makes it an agentic workflow?

- **Tool orchestration:** MCP stdio client discovers four tools, executes a bounded, severity-dependent 3–4 call workflow, records responses and elapsed time.
- **Grounded planning:** deterministic baseline or structured Ollama JSON output; evidence references must identify retrieved tools.
- **Policy and control:** selected actions only, mandatory P1 escalation, pending proposals, distinct analyst/approver roles, expiration, optimistic concurrency and idempotent decisions.
- **Observability:** inspect per-tool results, recent run latency, failure indicators and a SHA-256 hash-linked audit chain.
- **Developer experience:** responsive operations console, typed API, SQLite WAL, Docker configuration, automated tests and GitHub Actions.

This is a **bounded workflow agent**, not an unrestricted autonomous operator. All incident data and state changes are simulated. It never connects to production infrastructure, deploys software, pages people, or runs arbitrary commands.

## Quick start

### Windows (Python 3.12)
Double-click `Start_OpsAgent.bat` or run:

```powershell
py -3.12 start.py
```

Open **http://127.0.0.1:8002**. The launcher installs dependencies into its own virtual environment.

### Manual setup (Windows / macOS / Linux)
```bash
git clone https://github.com/Rahul-1305/OpsAgent.git
cd OpsAgent
python -m venv .venv
# Activate .venv with the appropriate command for your shell.
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8002
```

## Five-minute demo

1. Load the demo incidents as **Analyst**.
2. Triage **INC-101**, P1, in Rules mode. Inspect four real MCP calls and the pending escalation proposal.
3. The incident stays open. Switch to **Approver**, review and approve. Observe status become escalated and audit verification.
4. Triage and reject a P2 proposal; observe the incident stays open. A P3 calls only three tools.
5. Inspect the run trace. Open `/docs` for the API. See [DEMO.md](DEMO.md) for role/token and retry demonstrations.

## Optional real LLM mode

Install Ollama separately and download a model:

```bash
ollama pull qwen2.5:3b
ollama serve
```

If Ollama is already running, do not start another daemon. Set `OLLAMA_MODEL` or `OLLAMA_URL` if needed in your shell, start OpsAgent, choose **Ollama LLM** in the dashboard, and triage a fresh open incident. Missing/invalid provider output returns an error; the planner does not silently substitute rules. Real model inference depends on your hardware/model and has not been verified in the development environment.

## Authentication modes

Default local **demo mode** lets you switch simulated roles via the dashboard; this is not authentication. For real role-token enforcement, export two distinct ASCII bearer tokens (at least 16 characters) in the server's environment, `OPS_ANALYST_TOKEN` and `OPS_APPROVER_TOKEN`. Enter the matching token in the UI; the role header cannot bypass token enforcement. Do not commit secrets. `.env.example` lists variables; Python does not auto-load the file. Partial or duplicate configuration fails closed.

Keep the server bound to localhost. The tokens are shared role credentials, not per-user identity or internet-ready authorization. See [SECURITY.md](SECURITY.md).

## Architecture

```text
 Browser console / API client
            |
     FastAPI role gate
            |
     Bounded orchestrator
       /           \\
 MCP stdio       Rules or Ollama
 read-only       structured plan
       \\           /
     Allowlist + P1 policy
            |
   Pending proposal (version + TTL)
            |
    Separate approver decision
            |
    SQLite transaction + audit chain
```

| Endpoint | Responsibility |
|---|---|
| GET /api/health | Health/config mode |
| GET /api/state | Incidents, proposals, traces, audit |
| POST /api/demo | Idempotent synthetic seed (analyst) |
| POST /api/triage | Evidence gathering and proposal (analyst) |
| POST /api/proposals/{id}/decision | Approve or reject (approver) |

## Local validation

```bash
python -m unittest discover -v
python smoke.py
python evaluate.py
node --check dashboard.js
```

- 29 automated tests, including real MCP stdio integration and model contract test doubles.
- 6 synthetic rules-policy fixtures with actual MCP evidence and pre-approval state checks; not an LLM accuracy benchmark.
- Live HTTP smoke test, including dashboard asset and approval flow.
- CI workflow, Docker and Compose supplied; see [validation report](VALIDATION.md) for verified vs unverified features.

## Docker (optional)

```bash
docker compose up --build
```

The host port is bound to 127.0.0.1. A named volume persists synthetic data. Docker runtime is not verified here.

## Scope and next steps

The app uses synthetic incident data. It has no integrations with live infrastructure. No public service, independent model-quality evaluation, production identity system, or external audit anchor is claimed. The hash chain detects accidental or unsophisticated record edits, not a privileged adversary who can rewrite the chain. Future work: authenticated users, durable async jobs, external observability, signed audit checkpoints, and independent LLM evaluation.

No software license has been selected. Refer to [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md) for development details.
