# Sam's console

The human-in-the-loop screen for TicketPilot. Sam (a Ledgerly support agent) works the queue here: tickets sorted by
priority and risk, the triage result with its reasoning, and Approve/Decline for any action an agent proposes.
Agents propose; Sam decides.

![Inbox and ticket detail](screenshots/01-inbox.png)

## Run it

```bash
make db-up            # Postgres + pgvector with the Ledgerly seed (or point DATABASE_URL anywhere)
make console-seed     # triage the 11 seed tickets for real: 11 Haiku calls, about $0.0015 total
make console          # http://localhost:8501
make test-console     # read-side tests (no model calls)
```

## What it shows

| Area | Source | State |
|---|---|---|
| Inbox: P1-P4, risk tier, injection and social-engineering flags, needs-review | `tickets` + latest `triage_results` | Live |
| Triage detail: category, priority + SLA, risk, confidence, rationale, guardrail overrides, cost, latency | `triage_results`, `audit_log` | Live |
| Langfuse trace link | `audit_log.detail.trace_id` + `LANGFUSE_PROJECT_ID` | Live (raw trace id until the project id is set) |
| Cited sources | knowledge agent | Placeholder |
| Draft reply | drafting agent | Placeholder |
| Proposed action + Approve/Decline | `proposed_actions`, action service | Shows proposals; buttons disabled until `TICKETPILOT_ACTION_API_URL` is set |
| Audit trail | `audit_log` | Live |

## Design choices

- **Read-only against the DB.** The console never writes an approval. Approve/Decline call the action service, so
  there is one audited write path that can move money, and the `proposed_actions` CHECKs (human approver, no
  `agent:` identity) stay the last line of defence.
  Expected contract (to confirm with the action agent): `POST {TICKETPILOT_ACTION_API_URL}/proposals/{id}/decision`
  with `{"decision": "approve" | "reject", "approver": "human:<name>", "note": "..."}`.
- **Untrusted text is never rendered.** The ticket body is shown with `st.text` (no markdown, links or HTML). Subject,
  sender and model rationale are markdown-escaped (`data.md_escape`), so a ticket cannot plant a link or fake UI.
- **Queue order is deterministic code**, not the model: priority (SLA), then risk tier, then age. Untriaged last.
- **No LLM calls in the UI.** It reads what the agents already wrote, so opening the console costs nothing.

Known gaps (fine for a demo, not for production): no sign-in (the "Reviewer" box is self-declared), no
per-customer row-level security, one DB connection shared across sessions.

## Shareable hosted demo (not deployed; needs Rebecca's OK)

Recommended: **Streamlit Community Cloud (free) + a hosted Postgres seeded with `make db-load`.**

1. Create a Postgres: Supabase or Neon free tier. Run `make db-load DATABASE_URL=<their url>` then
   `make console-seed DATABASE_URL=<their url>` once (about $0.0015).
2. In Streamlit Community Cloud: New app -> repo `rr0214/ticketpilot`, entry point `console/app.py`.
   Add `DATABASE_URL` (and optionally `LANGFUSE_BASE_URL`, `LANGFUSE_PROJECT_ID`) under Secrets.
   No model key is needed: the console makes no model calls.
3. Restrict viewers to invited emails, or make it public (all data is synthetic).

| Option | Cost | Tradeoff |
|---|---|---|
| Streamlit Community Cloud | Free | Sleeps after a stretch without traffic; first visit then takes ~30s to wake. Open it before an interview. |
| Supabase free | Free | Pauses after 7 days idle (one click to resume). Has pgvector and a table viewer, nice to show. |
| Neon free | Free | Scales to zero instead of pausing, so it wakes on its own in about a second. No Supabase dashboard. |
| Next.js on Vercel | Free, more build time | Product-grade polish; a week of web work instead of a day. Upgrade path, not now. |

Give the hosted console a read-only database user (it only runs SELECTs), never the owner credentials.
