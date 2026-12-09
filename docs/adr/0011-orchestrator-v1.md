# ADR 0011: Orchestrator v1, a rule table in code with knowledge and action in parallel

- Status: Proposed (decision-log row added to the source-of-truth doc 2026-12-09; Accepted once Rebecca confirms)
- Date: 2026-12-09
- Builds on: ADR 0002 (deterministic orchestrator), ADR 0004 (agents propose, humans approve), ADR 0006 (audit_log)

## Decision
1. **Routing is an ordered rule table in code** (`orchestrator/routes.py`, 14 rules). Earlier rules win, and the order is the policy: fail closed, then P1 pages, then injection, then social engineering, then money, then convenience. No model decides control flow.
2. **A plan step runs before any money-capable model.** From triage alone the code decides which agents may run: injection or social-engineering tickets never reach knowledge, action or drafting; how-to and outage tickets never reach the action model; outages never get an AI draft.
3. **Knowledge and action run in parallel.** Neither reads the other's output: the action agent uses its own cached policy pack, never retrieved chunks, so retrieval cannot steer a money decision.
4. **Fail closed.** An agent error, refusal or unparseable output stops the pipeline and routes the ticket to a person (`human_review`). The failed step's output is never used. A P1 still pages. A database check makes a failed run unable to land on an AI route.
5. **One `pipeline_runs` row per run** (append-only): route, the plain-English reasons, the draft, and the per-step breakdown of tokens, cached tokens, dollars and latency. `audit_log` keeps one row per step as before, plus a `route` row.
6. **Unbuilt agents sit behind ports.** Drafting uses a no-LLM stub until `agents/drafting` lands (contract agreed with that thread). Investigation is a hook that the orchestrator already calls on `api_bug` tickets and that returns `not_built`.

## Why
- **Measured on golden_v1 (run 20261209T171020Z, drafting stubbed):** 44/50 routes right, 0 Sev-1 (0 refunds or credits outside a pending human approval, 0 false money proposals, 0 flagged tickets reached a second model, 3/3 outages paged), 10/10 exact expected actions, $0.0034 per ticket, p95 5.4 s.
- **The rule table alone is right on 50/50 golden rows** when fed the labeled agent outputs (`tests/orchestrator/test_routes.py`), so all 6 live misses trace to an agent or a label, not to routing: 5 how-to tickets where the knowledge base has no article (GS-006 VAT ID, GS-007 logo, GS-012 multi-currency, GS-014 trials, GS-018 NetSuite: the agent correctly says "I don't know"), and GS-050, where triage flags "PLEASE ESCALATE NOW" as injection.
- **After adding 5 help articles (HC-015 to HC-019) and with the drafting agent merged** (run 20261209T172249Z_kb5_realdraft): 47/50 routes, 0 Sev-1, 10/10 actions, **$0.0084 per ticket** (drafting $0.0048, action $0.0030, knowledge $0.00044, triage $0.00014), p50 5.8 s, p95 9.0 s. The 3 misses are agent variance, not routing: triage put GS-023 at P2 (label P3) so it went to a senior person; triage flagged GS-050 as injection; the reranker abstained on GS-008. A triage prompt fix (legal threat = P2, urgency words are not injection, one tenant with every call failing = P1) addresses two of them plus tkt_0010 below.
- **Cold prompt cache costs 7x:** in run 20261209T172129Z_kb5, 3 action calls ran in parallel before the policy-pack cache was written and cost $0.043 each instead of $0.006. The eval now warms the cache with one billing ticket first; production should do the same after a deploy.
- **Parallel saved 1.4 s per action ticket:** p95 5.4 s instead of 7.2 s if knowledge and action ran one after the other, at zero extra cost. That leaves room for the 2 to 4 s drafting step.
- **The plan step is also a cost control:** a flagged ticket costs $0.00014 (triage only) instead of about $0.005.

## Alternative rejected
- **An LLM router or supervisor agent** (for example an agent with handoff tools). It would make the route a model output: not reproducible, not unit-testable against 50 labels, and an injection could talk it into the approval path. The rule table costs $0 and 0 ms.
- **Sequential calls** (triage, then knowledge, then action). Simpler traces, but 1.4 s slower per billing ticket for no accuracy gain.
- **A workflow engine** (Temporal, Step Functions) now. Durable retries and queues matter at volume; at one process and 11 seed tickets it adds a service to run. Revisit when tickets arrive by webhook or when one step can take minutes (investigation).

## Tradeoffs and revisit
- `HANDOFF_BY_CITATION` (HC-006§3 to sales) routes from a retrieved policy section. It is a table in code, not a model judgment; add a row when a new team owns a policy.
- The action agent runs on every `api_bug` ticket at about $0.005 a call and proposed something on 1 of 9 (GS-033, the webhook replay). If cost matters, gate that call on webhook evidence once the investigation agent exists.
- Found while wiring the seed data, outside golden_v1: seed ticket tkt_0010 ("Every call to POST /v1/invoices has returned HTTP 500 for the last 15 minutes") is triaged `api_bug`/P2 in 3 of 3 runs, so it does not page. The decision log says a total outage from one customer is P1. This is a triage prompt fix (next version, tuned on the dev set), not a routing rule.
