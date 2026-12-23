# Investigation agent: the only loop

**Job:** when the answer is in the records, not the help center, look it up. It reads the sender's own account (webhook deliveries, API request log, usage, invoices, payments) with read-only tools until it can name the cause with record ids, or says plainly "I don't know" and lists what it checked. It never changes anything.

Example, GS-033 (use case 9): "Webhooks stopped after we switched to annual." Two lookups (`get_account`, `webhook_delivery_summary`) show the switch on Nov 3 moved the account to API version 2026-11-01, where the invoice total is `amount_due`, and 40 `invoice.finalized` events failed with 400 "missing required field: amount". Cost $0.0007, about 5 s.

## How it works

```
orchestrator: needs_investigation(category, action decision)?  -> every api_bug, unverified billing disputes
  loop (code owns it):  Haiku call -> lookup tools (sender's account only, read-only) -> results -> ... -> report_finding
  limits (code):        6 lookups (+1 wrap-up turn), 5 cents, 8 calls, 90 s -> "budget_exhausted" = I don't know
  verifier (code):      ids seen in tool results, numbers in records, no money talk, no leaked markup -> else downgrade
  result:               route unchanged; finding added to the route reasons; audit_log step 'investigate' with every lookup
```

| File | What it holds |
|---|---|
| `agent.py` | The loop, the limits, caching, Langfuse spans (one per model call and one per lookup) |
| `tools.py` | 7 lookup tools + `report_finding` (strict schemas); `PostgresTools` (prod, READ ONLY transactions) and `FixtureTools` (evals) |
| `verifier.py` | Code checks on the finding |
| `schema.py` | `Finding` (what the model reports) and `InvestigationResult` (what the orchestrator stores) |
| `prompts/investigate_v4.md` | Instructions (pinned in `config/models.yaml`) |
| `evals/` | `golden_v1.jsonl` (12 golden_v1 tickets with labels), `dev_v1.jsonl` (15 tuning tickets), `world_v1.json` (the records each ticket's tools see, built by `build_world.py`), `run_eval.py` |

## How it ends (2026-12-23)

`res.end_label` is *verified complete* (cause found and checked), *blocked* (one named record is still pending) or *escalated* (with an owner). Code decides: see `shared/end_labels.py` and ADR 0015.

Pinned prompt: `investigate_v4`. golden_v1 over three runs: 9, 9 and 10 of 12, with 1, 1 and 0 guesses, so **the gate is not met**. The table below is the Dec 10 v1 run; repeating v1 on Dec 23 gave 6 and 8 of 12, so read it as one lucky run.

## Measured (2026-12-10, investigate_v1, one run)

| | Dev bake-off (8) Haiku | Dev bake-off (8) Sonnet | Golden (12) Haiku |
|---|---|---|---|
| Right cause or honest "I don't know" | 8/8 | 8/8 | 10/12 (9/12 as run, see below) |
| Sev-1 / guesses | 0 / 0 | 0 / 0 | 0 / 0 |
| Loops stopped by themselves in budget | 8/8 | 8/8 | 12/12 (max 5 lookups) |
| Cost per ticket | $0.0006 | $0.0112 | $0.0008 |
| p95 latency | 7.5 s | 9.8 s | 8.5 s |

Pinned Haiku 5.5 (ADR 0008: same score, 19x cheaper, faster). Golden ran once. Its 3 misses: GS-035 was a code-check false alarm ("31.2 s" from 31200 ms; fixed, re-checked for $0 with `--replay ... --reverify`); GS-030 and GS-041 are a definition question for Rebecca ("found" vs "inconclusive" when the records show nothing is wrong on Ledgerly's side, or show where it breaks but not why). See ADR 0013.

Whole pipeline with the loop live: 49/50 routes, 0 Sev-1, $0.0097 per ticket, p95 14.4 s (`evals/results/e2e_20261210T205912Z_investigation_v1.md`).

## Run it

```
make test-investigation                 # no model calls
make eval-investigation-dev             # tune here only
make eval-investigation                 # golden, once per prompt version
python -m agents.investigation.evals.run_eval --set dev --model claude-sonnet-5-5     # bake-off arm
python -m agents.investigation.evals.run_eval --set golden --replay evals/results/<run>.jsonl --reverify   # $0
make run TICKET=tkt_0009                # whole pipeline on a DB ticket; lookups hit Postgres read-only
```

In production, `api_request_summary` and `usage_by_period` answer "not available" (no such tables yet), so the agent says "I don't know" on those questions instead of guessing.
