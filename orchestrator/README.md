# Orchestrator

Plain code, **no LLM calls**. It runs every ticket through the agents in a fixed order, decides where the ticket goes with
an ordered rule table, and records what each step cost. Keeping control flow in code is what makes it auditable when
money moves, and keeps a model error to a bad proposal, never an executed action. Decision: [ADR 0011](../docs/adr/0011-orchestrator-v1.md).

```
ticket -> triage (Haiku) -> plan (code) -> knowledge (Haiku rerank) || action (Sonnet)   [parallel]
       -> investigation hook (not built) -> route (code) -> drafting (stub until agents/drafting lands)
       -> pipeline_runs + audit_log + proposed_actions (PENDING) + tickets.status, in one transaction
```

```bash
make run TICKET=tkt_0007     # one seed ticket, persisted; prints route, cost and latency per step
make console-seed            # every new seed ticket (what Sam's console shows)
make test-orchestrator       # rule table vs all 50 golden labels, fail-closed and flag guarantees ($0)
make eval-e2e                # whole pipeline on golden_v1, live (~120 calls, ~17 cents)
```

## Files

| File | What it does |
|---|---|
| `routes.py` | `plan()`: which agents may see the ticket, from triage alone. `route()`: the 14-rule table, each rule with its golden example. |
| `pipeline.py` | `Orchestrator.run(TicketIn) -> PipelineRun`: calls the agents, catches every failure, totals tokens, dollars and latency. |
| `store.py` | Persists one run in one transaction (each agent's own rows, `route` audit row, `pipeline_runs`, ticket status, priority and SLA). |
| `ports.py` | Drafting stub (same contract as the drafting agent) and the investigation hook. |
| `approval_gate.py` | The only path from a pending proposal to approved: only `human:` approvers, POL-010 roles, two people above $5,000. Also enforced by DB triggers. |
| `evals/run_eval.py` | End-to-end eval on golden_v1: route accuracy, Sev-1 money and paging checks, cost per ticket by step, p50 and p95. |

## Guarantees (each has a test in tests/orchestrator)

- **Fail closed:** triage, knowledge or action error, refusal or exception -> `human_review`, downstream steps skipped, no proposal kept. A P1 still pages. `pipeline_runs` has a check so a failed run cannot land on an AI route.
- **Flagged tickets reach no second model:** injection -> `human_review`, social engineering -> `security_review`, both cost $0.00014 (triage only).
- **how_to and outage never reach the action model;** outages never get an AI draft.
- **No money moves here:** proposals are written PENDING; approval is `approval_gate.py`; execution does not exist yet.
- **Every model call is counted** in `pipeline_runs.steps` (tokens in, cached, out, $, ms) and in the Langfuse trace (`orchestrator.route` span).

## Routes

| Route | When | Ticket status |
|---|---|---|
| `page_oncall` | P1 or outage (also when a later step failed) | escalated |
| `human_review` | any step failed; injection; disputed charge with no remedy; account change with nothing to propose | escalated |
| `security_review` | social engineering | escalated |
| `human_approval` | a verified proposal is pending, or a money claim needs verifying first | awaiting_approval |
| `clarify` | the action agent says the request is ambiguous | escalated |
| `engineering_handoff` | API bug with nothing to replay | escalated |
| `escalate_human` | knowledge base says "I don't know", or a P2 billing dispute | escalated |
| `sales_handoff` | the governing policy section (HC-006§3) belongs to sales | escalated |
| `auto_draft` | how-to answered from the knowledge base (a person still glances before sending) | drafted |
