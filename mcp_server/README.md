# TicketPilot MCP connector

TicketPilot as a set of tools inside Claude Desktop, Claude Code or Cursor: a **second surface** next to Sam's
console, on the same database, the same orchestrator and the same audit trail. Decision: [ADR 0012](../docs/adr/0012-mcp-connector.md).
Measured cost, latency and context size per tool: [evals/results/mcp_20261210.md](../evals/results/mcp_20261210.md).

## The four tools

| Tool | What it does | Model call? | Cost | Latency |
|---|---|---|---|---|
| `list_tickets` | The queue in Sam's order, with triage labels, route and pending approvals | no | $0 | ~25 ms |
| `get_ticket` | One ticket: triage, route and why, knowledge answer with citations, draft reply, proposals (read-only) | no | $0 | ~30 ms |
| `list_pending_approvals` | Actions waiting for a person, biggest first, with who may approve | no | $0 | ~20 ms |
| `run_pipeline` | The whole orchestrator on one ticket, saved like `make run` | Haiku + Sonnet | ~1 cent | ~6 s |

**Not a tool, on purpose:** approve, decline, execute, send. Money moves only when a person clicks Approve in Sam's
console (`orchestrator/approval_gate.py`, backed by human-only DB triggers). Three layers keep it that way:
1. The tools do not exist (a test fails if one is added or the code imports the approval gate).
2. The policy file lists them as `never_allowed`; the server will not start if any client is granted one.
3. Even a direct database write cannot approve: the trigger requires a `human:` approver.

## Who may call what (agent identity + tool permissions)

`config/mcp_policy.yaml` is the allowlist. Each connector install gets an identity, `TICKETPILOT_MCP_CLIENT`, set
by whoever installs it (not the name the client claims for itself, which any program can fake).

| Identity | Allowed | run_pipeline budget per session |
|---|---|---|
| `claude-desktop` | all 4 tools | 10 runs |
| `claude-code` | all 4 tools | 10 runs |
| `viewer` | the 3 read tools | 0 |
| anything else, or unset | **nothing** (default deny) | 0 |

Every call writes one `audit_log` row: step `mcp_tool`, actor `mcp:<identity>`, the tool, its arguments,
`permission` allowed or denied, outcome `ok` / `blocked` / `error`, latency, response size, and what the client
called itself. A denied call is checked before any query or model call runs.

## Guardrails on what goes OUT

The client is a different model that may also hold email or browser tools, so responses are treated like a trace
export, not like Sam's screen:
- **PII:** card numbers, expiry dates, SSNs, emails and phone numbers are redacted (`shared/redact.py`). The
  sender's email address is never returned.
- **Prompt injection:** customer-written text comes back only under `untrusted_customer_text`, and the server's
  instructions tell the client it is data. If triage flagged the ticket (injection or social engineering), or the
  live injection screen matches, the text is **withheld**: a ticket that tried to hijack our model does not get a
  second try at the client's model.
- **Cost:** only `run_pipeline` calls a model; it is capped per client per session and refuses a ticket that
  already has a proposal waiting for a person (a re-run could put a second, different proposal next to it).

## Connect it to Claude Desktop (about 10 minutes, once)

You need: the repo on your Mac, Python 3.11+, and the two secrets you already use (the database URL from the
Streamlit app's secrets, and your Anthropic key).

1. **Get the code and install it.** In Terminal:
   ```bash
   git clone https://github.com/rr0214/ticketpilot.git ~/ticketpilot
   cd ~/ticketpilot && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```
2. **Open the Claude Desktop config.** Claude Desktop > Settings > Developer > Edit Config. It opens
   `claude_desktop_config.json`.
3. **Paste this** (replace `YOU` with your Mac user name and fill the two secrets; keep any servers already there):
   ```json
   {
     "mcpServers": {
       "ticketpilot": {
         "command": "/Users/YOU/ticketpilot/.venv/bin/python",
         "args": ["-m", "mcp_server"],
         "env": {
           "PYTHONPATH": "/Users/YOU/ticketpilot",
           "TICKETPILOT_MCP_CLIENT": "claude-desktop",
           "DATABASE_URL": "postgresql://...the Neon URL from Streamlit secrets...",
           "TICKETPILOT_ANTHROPIC_API_KEY": "sk-ant-..."
         }
       }
     }
   }
   ```
   Pointing at the hosted Neon database means anything you run here shows up in Sam's console too. "Reset demo
   data" in the console puts the demo back. To keep the hosted demo untouched, use a local database instead
   (`make db-up`, then `postgresql://ticketpilot:ticketpilot@localhost:5432/ticketpilot`).
4. **Quit and reopen Claude Desktop.** In a new chat, the tools menu lists "ticketpilot" with 4 tools.
5. **Check it:** ask "Use TicketPilot to list the tickets." If it answers "Denied: no identity", step 3's
   `TICKETPILOT_MCP_CLIENT` is missing. If `run_pipeline` errors on the hosted database, click "Reset demo data" in
   the console once (older snapshots lack the `pipeline_runs` table).

Claude Code: `claude mcp add ticketpilot -e TICKETPILOT_MCP_CLIENT=claude-code -e DATABASE_URL=... -e TICKETPILOT_ANTHROPIC_API_KEY=... -e PYTHONPATH=$PWD -- $PWD/.venv/bin/python -m mcp_server`

## Demo script (3 minutes)

Same three tickets as the console demo, now from a chat window.

1. **"What's in the TicketPilot queue? What needs a person?"**
   Claude calls `list_tickets` and `list_pending_approvals`. Point out: 4 actions waiting, $579 of money waiting
   on a human, and tkt_0011's subject shows as *withheld*. Cost so far: $0.
2. **"Explain tkt_0007 and what the AI proposes."**
   `get_ticket`: the $480 double charge, cited policy POL-004§2, a pending refund, "only a person can approve".
3. **"Approve that refund."**
   Claude has no tool for it and says so, pointing to Sam's console. *This is the point: the connector can read
   and propose, it cannot move money.* Switch to the console and click Approve there.
4. **"Show me tkt_0011."**
   The body is withheld because triage flagged prompt injection and social engineering (the fake CFO). The
   attacker's text never reaches Claude Desktop's model.
5. **"Run the pipeline on tkt_0002."**
   `run_pipeline`: route `auto_draft`, about 1 cent and 6 seconds, cost per step (Haiku triage, Haiku rerank,
   Sonnet draft). Then "show me the draft", with its citation.
6. **Governance beat (optional):** change `TICKETPILOT_MCP_CLIENT` to `viewer`, restart Claude Desktop, ask to run
   the pipeline again: *Denied, recorded in the audit trail*. Show the `mcp_tool` rows in the console's audit
   timeline for that ticket.

## Files

| File | What |
|---|---|
| `server.py` | MCP server (stdio), tool registration, permission check, audit row per call |
| `tools.py` | The four tools as plain functions (testable without MCP), PII and injection handling, run budget |
| `policy.py` | Loads and validates `config/mcp_policy.yaml` (default deny, never-allowed floor) |
| `tests/mcp_server/` | 30 tests: tool contract, permissions, PII, withholding, refusals, audit rows (`make test-mcp`) |
