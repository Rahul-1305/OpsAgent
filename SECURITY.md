# Safety and security boundaries

OpsAgent is a local, single-workspace portfolio simulation. Keep it on loopback. It makes **no actual operational changes** to production systems.

## Controls
- MCP tools are read-only synthetic lookups; the orchestrator uses a fixed allowlist, time and call budgets.
- Strict structured planner response and evidence-name checks; mandatory P1 escalation enforced independently of model output.
- Separate analyst/approver endpoints; optional distinct ASCII bearer tokens of at least 16 characters. In demo mode roles are simulated, not authenticated.
- Version checks, one pending proposal per incident, 15-minute expiry, transactional updates, terminal decision idempotence.
- Same-origin UI, textContent rendering for untrusted data, no token persistence by the UI, strict content/security headers for the main console.
- Bounded provider response and HTTP timeout; model failure does not fall back to an unrequested planner.
- Hash-linked audit records detect inconsistent edits but are not signed or externally anchored.

## Limitations
No per-user identity, MFA, TLS termination, rate limiting, distributed locks, external logging, secrets manager, live infrastructure isolation or independent prompt-injection robustness evaluation. Shared tokens are not a production identity system. Anyone with local filesystem/DB authority can alter state; an adversary can recompute a whole chain. Logs/traces may contain evidence; demo uses synthetic data. An operator-configured Ollama endpoint receives tool evidence, so do not send private data to untrusted services.

## Reporting
Do not post secrets or personal data in public issues. Report a reproducible benign issue with version, expected/actual behavior and synthetic steps. Never test systems you do not control.
