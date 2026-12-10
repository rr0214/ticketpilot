# ADR 0014: Investigation agent v1, the one agent that loops

- Status: Proposed (decision-log row added to the source-of-truth doc 2026-12-10; Accepted once Rebecca confirms)
- Date: 2026-12-10
- Builds on: ADR 0002 (only Investigation loops), ADR 0008 (right-sized models), ADR 0011 (orchestrator port)

## Decision
1. **A tool-use loop on Claude Haiku 5.5** (adaptive thinking, effort medium) with **7 read-only tools** and a
   terminal `submit_finding` tool with a strict schema (root-cause code enum, next-step enum, evidence ids).
2. **Hard budget of 8 model turns**; the last turn is told to submit. Up to 4 tool calls per turn.
3. **Tools are bound to one customer in code** (the model never passes a customer id); the one cross-tenant tool
   returns aggregate counts only. Every call runs in a `READ ONLY` transaction.
4. **Merchant-controlled text** (their endpoint's response bodies) comes back as `untrusted_merchant_text`.
5. **A code verifier** keeps only evidence ids and KB citations that some tool actually returned this run, and
   downgrades "found" with no verifiable evidence to "inconclusive".
6. **Wired into the orchestrator** for `api_bug` tickets on the live path (`python -m orchestrator`), recorded as an
   `investigate` audit row and shown in Sam's console. Routing does not depend on the finding in v1.

## Why (measured, dev_v1: 5 cases backed by planted seed data, 3 runs each)
- **Haiku 5.5: 15/15 runs pass**, 0/3 followed the planted injection, mean 3.6 turns (max 4 of 8),
  **$0.0015 per investigation**, p95 10.4 s (`evals/results/investigation_20261210T210117Z_claude-haiku-5-5.md`).
- **Sonnet 5.5: 12/15**, $0.0152 per investigation (10x), p95 9.2 s, 2.4 turns. All 3 misses are INV-05 (merchant
  endpoint failing): Sonnet chose `ask_customer_for_details` instead of `customer_fix`. Defensible, but not the label.
  ADR 0008 rule: upgrade only when the cheaper model fails its eval. It did not.
- **The eval caught a bug in our verifier, not the model:** the first run kept 0 of the citations the model made,
  because JSON escaped `§` as `§` and the allow-list regex never matched. Fixed (`ensure_ascii=False`); 12/15
  Haiku runs now carry verified citations (`run 20261210T205835Z` before the prompt wording fix).
- **Prompt caching is doing the work:** 218,613 cached input tokens vs 216 uncached across 15 runs; each turn
  re-reads tools + system + history from cache at a tenth of the price.

## Alternative rejected
- **Sonnet 5.5** (10x cost, 3 label misses). **A single call with all data pasted in** (cheaper per call, but the
  context would carry every log row for every ticket; picking the next query from the last result is the point).
- **Managed Agents** (Anthropic-hosted loop and sandbox). Strong default for agents, but our tools must read our own
  Postgres inside our network with per-customer scoping, and we need to own every step for the audit trail.
- **Generic SQL tool** ("run any SELECT"): flexible, but the model could read any tenant and any column. Seven narrow
  tools keep the blast radius to one customer and make every call explainable.

## Tradeoffs and revisit
- dev_v1 is 5 cases, all planted by us; labels are DRAFT until Rebecca reviews them. A golden set with more failure
  modes (auth, idempotency bugs, SDK changes: GS-034, GS-035, GS-037) needs seed data for each.
- Outage tickets (like tkt_0010, triaged `outage`/P1) page immediately and skip investigation. Running it after the
  page to enrich the incident is a routing decision for Rebecca.
- Revisit the model when the dev set grows or a case needs more than 4 turns.
