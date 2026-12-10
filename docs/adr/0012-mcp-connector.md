# ADR 0012: MCP connector, a second surface with read tools, one run tool and a per-client allowlist

- Status: Proposed (decision-log row added to the source-of-truth doc 2026-12-10; Accepted once Rebecca confirms)
- Date: 2026-12-10
- Builds on: ADR 0004 (agents propose, humans approve), ADR 0006 (audit_log), ADR 0011 (orchestrator v1)
- Closes the open question "Tool interface: MCP server, or plain functions first" (docs/adr/README.md)

## Decision
1. **TicketPilot ships as an MCP server** (`python -m mcp_server`, stdio) so it works inside Claude Desktop, Claude
   Code and Cursor, next to Sam's console. Same database, same orchestrator, same audit trail.
2. **Four tools:** `list_tickets`, `get_ticket`, `list_pending_approvals` (read-only, plain SQL, $0) and
   `run_pipeline` (the orchestrator on one existing ticket, PENDING proposals only). No approve, decline, execute or
   send tool exists.
3. **Agent identity and tool permissions:** each install sets `TICKETPILOT_MCP_CLIENT`; `config/mcp_policy.yaml`
   maps identity to allowed tools and a model-call budget. Default deny. `never_allowed` (approve, decline,
   execute, send) is a floor: the server refuses to start if any client is granted one.
4. **Every call is audited**, including denied and refused ones: `audit_log` step `mcp_tool`, actor
   `mcp:<identity>`, permission, outcome, latency, response size.
5. **Outbound guardrails:** PII redacted with the trace redactor; customer text returned only under
   `untrusted_customer_text` and withheld when triage or the live screen flags injection or social engineering.
6. **Responses are compact JSON text**, not the SDK's pretty-printed structured output.

## Why
- **Multi-surface, one brain:** the console and the connector read the same rows (`console/data.py`), so they
  cannot disagree about a ticket, and a run started in Claude Desktop appears in Sam's console. Reads are $0 and
  ~25 ms because they never re-run an agent (evals/results/mcp_20261210.md).
- **The money rule survives a new surface:** an MCP client is an AI agent we do not control. Approvals stay where
  ADR 0004 put them, behind three independent layers (no tool, policy floor, human-only DB trigger).
- **Indirect prompt injection is the new risk.** The client model may also hold email or browser tools. A ticket
  that tried to hijack our triage (tkt_0011, the fake CFO) must not get a second try at that model, so its text is
  withheld (496 tokens returned instead of the body).
- **Identity from the installer, not the client:** the MCP handshake's client name is self-reported. Recorded for
  forensics, trusted for nothing.
- **Context is the client's cost:** a get_ticket response is ~1,425 tokens, about $0.003 of a Sonnet-class
  client's spend, 20x our triage call. Compact JSON cut response tokens 13% to 31%; tool definitions are 909
  tokens per client turn.
- **Re-run guard:** run_pipeline refuses a ticket with a proposal already waiting for a person, so a chat cannot
  stack a second, different refund proposal beside the one Sam is reviewing.

## Alternative rejected
- **Policy engine plus IdP now (OPA or OpenFGA, Keycloak or Okta, OAuth 2.1 per the MCP authorization spec).**
  The right design for remote HTTP clients, many tenants or policy owned outside engineering. With one local stdio
  client it adds two services and a network hop per call while protecting nothing more. The YAML allowlist has the
  same shape (identity -> tools), so moving it behind an engine later does not change the tools.
- **An approve tool gated by a confirmation prompt.** Client-side confirmations are UX, not control: the human
  clicking "allow" is approving a tool call, not reviewing evidence the way Sam's console shows it.
- **Exposing each agent as its own tool** (triage, retrieve, propose). It would let the client model choreograph
  the agents, which is exactly the LLM-as-orchestrator design ADR 0011 rejected.
- **A `create_ticket` tool.** Better demo, but it needs a sender identity and a new channel value; run on existing
  tickets first.
- **Hiding tools a client may not call.** Saves ~230 tokens per hidden tool per turn, but then denials never
  happen and are never audited, which removes the governance evidence. Revisit for clients with many tools.

## Tradeoffs and revisit
- stdio means one user per server process, launched with that user's database and API key. A hosted, multi-user
  connector needs Streamable HTTP plus OAuth: that is when the policy engine becomes worth it.
- Free-text names are not redacted (regex only, same gap as traces).
- Argument-validation failures (for example a malformed ticket id) are rejected by the MCP SDK before our code
  runs, so they are not in audit_log.
