# Sam's console

The human-in-the-loop screen for TicketPilot. Sam (a Ledgerly support agent) works the queue here: tickets sorted by
priority and risk, the triage result with its reasoning, and Approve/Decline for any action an agent proposes.
Agents propose; Sam decides.

Two tabs: **Demo** walks the locked 3-ticket story (easy, normal, dangerous; script in
[docs/demo_script.md](../docs/demo_script.md)), and **Full inbox** is the whole queue.

![Demo mode](screenshots/1-demo-easy.png)

## Run it

```bash
make db-up            # Postgres + pgvector with the Ledgerly seed (or point DATABASE_URL anywhere)
make console-seed     # KB ingest, triage + knowledge on the 11 seed tickets, proposals once the action agent is merged
                      # (about 22 Haiku calls plus one action call: under 2 cents)
make console          # http://localhost:8501
make test-console     # read-side tests (no model calls)
```

## What it shows

| Area | Source | State |
|---|---|---|
| Inbox: P1-P4, risk tier, injection and social-engineering flags, needs-review | `tickets` + latest `triage_results` | Live |
| Triage detail: category, priority + SLA, risk, confidence, rationale, guardrail overrides, cost, latency | `triage_results`, `audit_log` | Live |
| Langfuse trace link | `audit_log.detail.trace_id` + `LANGFUSE_PROJECT_ID` | Live (raw trace id until the project id is set) |
| Cited sources (or "I don't know") | knowledge agent result in `audit_log` (step `retrieve`), written by `console/run_knowledge.py` | Live |
| Account evidence for billing disputes | `payments`, same amount within 24h marked | Live (read-only stand-in for the investigation agent) |
| Draft reply | drafting agent | Placeholder |
| Proposed action + Approve/Decline | `proposed_actions`, `orchestrator/approval_gate.py` | Shows proposals; buttons enable automatically once the action agent's gate is merged |
| "Quick check" or "Check closely", with one reason | rules in `console/review.py` (no model call) | Live |
| Audit trail | `audit_log` | Live |

## Design choices

- **The console never writes an approval itself.** Approve/Decline call `orchestrator/approval_gate.py`
  (`approve`/`decline`, in-process, nothing extra to host), so there is one audited write path that can move money.
  The gate enforces roles, the two-person rule over $5,000 and preconditions; the `proposed_actions` CHECKs (human
  approver, no `agent:` identity) stay the last line of defence. The gate's error messages are shown to Sam as-is.
- **`run_knowledge.py` is a stand-in for the orchestrator**: it hands each triaged ticket to the knowledge agent and
  writes the result to `audit_log`, so opening the console stays $0. It moves to `orchestrator/` when that lands.
- **Untrusted text is never rendered.** The ticket body is shown with `st.text` (no markdown, links or HTML). Subject,
  sender and model rationale are markdown-escaped (`data.md_escape`), so a ticket cannot plant a link or fake UI.
- **Queue order is deterministic code**, not the model: priority (SLA), then risk tier, then age. Untriaged last.
- **No LLM calls in the UI.** It reads what the agents already wrote, so opening the console costs nothing.
- **Demo mode is data, not a fork.** `data.DEMO_TICKETS` names the three tickets and their captions; both tabs share
  one detail view, so the demo can never drift from the real product.

Known gaps (fine for a demo, not for production): no sign-in (the "Reviewer" box is self-declared), no
per-customer row-level security, one DB connection shared across sessions.

## Shareable hosted demo (not deployed; needs Rebecca's OK)

Recommended: **Streamlit Community Cloud (free) + a hosted Postgres seeded with `make db-load`.**

1. Create a Postgres: Supabase or Neon free tier. Run `make db-load DATABASE_URL=<their url>` then
   `make console-seed DATABASE_URL=<their url>` once (about $0.0015).
2. In Streamlit Community Cloud: New app -> repo `rr0214/ticketpilot`, entry point `console/app.py`.
   Add `DATABASE_URL` (and optionally `LANGFUSE_BASE_URL`, `LANGFUSE_PROJECT_ID`) under Secrets.
   No model key is needed to view it (seeding runs once, locally or in CI).
3. Restrict viewers to invited emails, or make it public (all data is synthetic).

| Option | Cost | Tradeoff |
|---|---|---|
| Streamlit Community Cloud | Free | Sleeps after a stretch without traffic; first visit then takes ~30s to wake. Open it before an interview. |
| Supabase free | Free | Pauses after 7 days idle (one click to resume). Has pgvector and a table viewer, nice to show. |
| Neon free | Free | Scales to zero instead of pausing, so it wakes on its own in about a second. No Supabase dashboard. |
| Next.js on Vercel | Free, more build time | Product-grade polish; a week of web work instead of a day. Upgrade path, not now. |

Give the hosted console a read-only database user (it only runs SELECTs), never the owner credentials.
