# Demo and recruiter walkthrough

## 90-second recording outline

- 0:00–0:15 — Explain the problem: incident triage needs evidence and traceable approval, not uncontrolled AI actions.
- 0:15–0:35 — Analyst loads six synthetic incidents and triages P1 payments. Expand MCP calls to show incident, runbook, telemetry and change context.
- 0:35–0:55 — Show pending proposal: incident is still open. Switch to Approver, approve and confirm. Explain version guard, transaction and audit.
- 0:55–1:10 — Triage another incident, reject it as Approver, then show unchanged status.
- 1:10–1:30 — Show tests and evaluation report; distinguish implemented optional Ollama mode from verified deterministic workflow.

## Extra demonstrations

- P3 reads three tools; P1/P2 read four. No write tools are discoverable.
- Repeat approval through interactive API using identical proposal ID; response changed=false.
- Attempt approval with Analyst role (403); then approve with Approver.
- Enable two distinct role tokens and check analyst token cannot approve even if demo-role header claims approver.
- Turn off Ollama and select Ollama mode: explicit 502 with failed-run trace, no proposal or incident mutation.
- Use `python smoke.py` to repeat a live HTTP workflow in an isolated store.

Only synthetic data is included. No real alerts, customer data or infrastructure actions.
