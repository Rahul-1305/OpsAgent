# Architecture and engineering decisions

## Responsibilities

| Module | Responsibility |
|---|---|
| `app.py` | Typed API, role checks and security headers |
| `agent.py` | MCP stdio lifecycle, conditional tool routing, traces, policy validation |
| `mcp_server.py` | Separate FastMCP process exposing four read-only synthetic tools |
| `provider.py` | Optional structured Ollama response, strict schema, timeout and bounded response |
| `store.py` | SQLite schema, transaction and state machine, audit hash chain |
| `dashboard.*` | Same-origin UI and human approval inbox |
| `evaluate.py` | Isolated synthetic fixtures exercising real MCP and deterministic planner |

## Sequence
1. Analyst sends incident ID and planner mode. Server validates the request and role.
2. MCP client starts a subprocess with the selected database, initializes and lists tools. Only the fixed named tool allowlist may be invoked.
3. Read incident, severity runbook, telemetry; for P1/P2 also read change context. Budget: 4 calls and 25 seconds for discovery/evidence.
4. Rules produce a deterministic proposal, or Ollama returns a structured action/reason/evidence reference object. Evidence references must be a subset of retrieved tool names; P1 forces escalation. Ollama has a 45-second HTTP timeout. No unbounded model loop.
5. In a transaction recheck the incident snapshot/version and ensure no other pending proposal. Persist run and proposal; incident status remains unchanged.
6. Distinct role gate controls decision API. A single transaction expires proposals, applies version-checked allowed transition, updates proposal and appends an audit event.
7. Retry on a terminal proposal returns its existing state without a second mutation.

## State machine

```
incident: open -> escalated OR investigating (approved only)
proposal: pending -> approved | rejected | expired | stale
```

Expiration uses server time and 15-minute TTL. A partial unique index enforces one pending proposal per incident. SQLite BEGIN IMMEDIATE serializes writers. Incident version guards against stale approval. Audit chain uses canonical JSON, previous hash, SHA-256 and event detail. No external signature/anchor, so privileged rewriting is not prevented.

## Design rationale

MCP standardizes client/server tool discovery and calls. Separating read evidence from writes reduces model authority. Role decisions are separate from model output; rules are a no-LLM reproducible baseline. Tool results are untrusted inputs, not instructions. Policy validates action and severity, not correctness of natural-language reasoning. This is intentionally a small single-workspace reference implementation, not a distributed orchestrator.
