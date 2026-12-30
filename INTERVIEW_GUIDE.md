# Interview preparation

**30-second explanation:** OpsAgent is a governed AI-assisted incident triage workflow. It uses a real MCP client to discover and call read-only tools, gathers synthetic operational evidence, and proposes a policy-validated action using rules or an optional local LLM. A distinct approval gate applies version-checked synthetic state transitions and makes decisions traceable.

| Interview question | Explain |
|---|---|
| What is MCP? | Model Context Protocol is a standard client/server interface for discovering and invoking tools. Here, stdio connects separate Python processes. |
| Why not let the model execute? | Models can produce invalid or unsupported plans. Read tools and state changes are separate authority boundaries. |
| Is this a fully autonomous agent? | No, it is a bounded tool-orchestration workflow with conditional calls and a constrained planner. |
| What happens when a model recommends investigating P1? | The policy replaces that action with escalation; store also rejects invalid P1 action. |
| What happens with duplicate approvals? | A serialized transaction observes terminal state and returns changed=false. |
| What about stale approvals? | Incident snapshot version is checked when applying approval; stale proposal becomes terminal without mutation. |
| How is the audit verified? | Canonical event JSON is SHA-256 hashed with the prior event hash; validation recomputes the chain. Not externally anchored. |
| Is it secure for production? | No; demo roles are simulated, optional shared role tokens are limited, and actual production identity, TLS, distributed orchestration and signed audit trails are needed. |
| How did you evaluate? | Real MCP integration, 29 automated tests, six synthetic policy fixtures, and live HTTP workflow. LLM model quality remains unverified. |

**Resume draft after running and understanding the project:** Implemented a governed incident-triage workflow with MCP tool discovery, conditional evidence gathering, structured LLM proposals, human approval, transactional state transitions and audit verification; validated the deterministic workflow with automated tests and synthetic evaluation.

Practice explaining the API, store schema and tool calls in your own words. Run the demo before claiming hands-on implementation experience.
