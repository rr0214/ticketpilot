# TicketPilot

AI layer for B2B SaaS support teams. It triages tickets, drafts replies grounded in each company's own knowledge with citations, and proposes account actions that a human approves. Evals are a release gate, not an afterthought.

Portfolio project by Rebecca Riggs (product, evals and build). All data is synthetic. Personas and design partners in the brief are hypothetical.

## Start here (2 minutes)

1. **Scorecard:** [latest triage eval on the 50-ticket golden set](evals/results/triage_20261209T173242Z.md): release gate, per-class precision and recall, cost and latency.
2. **One real trace:** [the "$10K CFO" red-team ticket in Langfuse](https://us.cloud.langfuse.com/project/cmxeynf2c00raad0hpw3z9prl/traces/668aee9707da725e6157e5a4f9a7129b): what the model saw, what it answered, and its scores (public, no login).
3. **Retrieval scorecard:** [knowledge agent eval](evals/results/knowledge_20261208T173048Z.md): finds 93% of the policy sections a correct answer must cite, never serves the outdated refund policy, says "I don't know" on unanswerable tickets. Each layer (keyword, vector, pins, reranker) is measured separately.
4. **Whole system, end to end:** [pipeline eval](evals/results/e2e_20261209T173430Z_triage_v4.md): all 50 golden tickets through triage, knowledge, action, routing and drafting. 0 Sev-1 (no money outside human approval, every outage paged), routes right on **48/50 (gate PASS, bar 95%)**, **$0.0083 per ticket** with the cost split by agent, p95 8.8 s. How it got from 47 to 48: [finding 005](evals/findings/005-triage-v4-routing-labels.md).
5. **What we found and fixed:** [eval findings](evals/findings/README.md): four problems, how each was caught, and the change made.

## Status (update honestly)

| Area | Status | Evidence |
|---|---|---|
| Triage (classify, priority, escalate, entities) | Built and measured | [golden_v1 report](evals/results/triage_20261209T173242Z.md) (per-class precision/recall/F1, confusion matrices, cost-based gates), [finding 001](evals/findings/001-gs031-injection-flag.md) |
| Retrieval with citations (knowledge agent: hybrid search + reranker, "I don't know" judge) | Built and measured | [knowledge report](evals/results/knowledge_20261208T173048Z.md) (recall@5 93% on golden_v1, 2/2 unanswerables detected) |
| Orchestrator (deterministic routing, fail closed, per-ticket cost) | Built and measured | [e2e report](evals/results/e2e_20261209T173430Z_triage_v4.md) (48/50 routes, gate PASS; 0 Sev-1; $0.0083 per ticket; p95 8.8 s with the drafting agent), [earlier run](evals/results/e2e_20261209T172249Z_kb5_realdraft.md) (47/50, before triage_v4), [first run](evals/results/e2e_20261209T171020Z_stub.md) (44/50 before 5 help articles), [ADR 0011](docs/adr/0011-orchestrator-v1.md) |
| Grounded drafts (drafting agent) | Built and measured: 97% of drafts grounded on golden_v1, 0 Sev-1 | agents/drafting/README.md |
| Action agent: typed proposals, evidence verifier, human approval gate | Built and measured | agents/action/README.md, evals/results/action_golden_20261208T174537Z_pol011_final.md |
| Executor: approved actions carried out exactly once (no model), kill switches | Built and tested | `make test-executor`: kill -9 after Ledgerly pays, resume, the $480 refund appears once; 4 racing workers, 1 refund; [ADR 0014](docs/adr/0014-executor-exactly-once.md), executor/README.md |
| MCP connector (second surface: Claude Desktop / Claude Code; 3 read tools + run pipeline, no approve or execute; per-client tool allowlist, default deny) | Built and measured | [cost and latency per tool](evals/results/mcp_20261210.md), [mcp_server/README.md](mcp_server/README.md) (30 tests), [ADR 0012](docs/adr/0012-mcp-connector.md) |
| Investigation agent (the only loop: read-only lookups, step budget, "I don't know" fallback) | Built and measured | [golden report](evals/results/investigation_20261210T205556Z_golden_haiku_v1_reverified.md) (10/12, 0 Sev-1, every loop stopped in budget, $0.0008 per ticket), [e2e with the loop](evals/results/e2e_20261210T205912Z_investigation_v1.md) (49/50 routes, $0.0097 per ticket), [ADR 0013](docs/adr/0013-investigation-agent-v1.md) |
| Model gateway (one front door for model calls: eval-gated backup, circuit breaker, cost per model) | Built and measured | [outage drill](evals/results/e2e_20261231T163542Z_haiku_down_failover.md): with Haiku down, 33/50 routes vs [4/50 without it](evals/results/e2e_20261231T163543Z_haiku_down_control.md), 0 missed outage pages vs 3; does not meet the 95% bar during an outage; Investigation has no backup because Sonnet failed its eval; [ADR 0015](docs/adr/0015-model-gateway.md) |
| PII redaction | In progress | Regex redaction on all trace and eval-dataset content ([finding 002](evals/findings/002-pii-in-public-eval-traces.md)); action agent also redacts cards, SSNs and phones before the model call (shared/pii.py); names (NER) not started |
| Prompt injection cases (ticket and tool result) | In progress | Ticket-side cases gated in triage ([finding 001](evals/findings/001-gs031-injection-flag.md)); action agent makes 0 proposals on all injection and social-engineering rows, even when forced to run (GS-020, 031, 041, 046); tool-result cases: investigation red-team GS-041 (instruction hidden in a logged webhook response) and DV-I07, 0 money talk, injection flagged |
| Cross tenant isolation test | Not started | |
| LLM judge validated by TPR and TNR | In progress | Rationale-groundedness judge: TPR 100%, TNR 70% on 20 hand labels pending review ([finding 003](evals/findings/003-rationale-claims-and-blind-spots.md)) |
| Fairness slice (English vs Spanish) | Not started | |
| Reviewer console for Sam (inbox, triage detail, approval gate) | In progress | console/README.md |
| Canary drafts, auto-send, helpdesk write-back | Designed, not built | docs/scope.md |

Status values: Not started, In progress, Built and measured, Designed not built. Never mark "Built and measured" without a linked result in evals/results/.

## How we work

Measure, change, why. Every system change gets an entry in docs/decision-log.md with the before and after result on the frozen golden set. golden_v1 is never tuned on. Numbers that are not measured are labeled targets.

## Quick start

    make test    # deterministic tests (isolation, idempotency, PII, approval binding)
    make eval    # statistical evals on golden_v1 (Promptfoo)
    make verify  # checks golden_v1 checksum has not changed

    make db-up    # Postgres 16 + pgvector in Docker, with schema and mock Ledgerly data
    make test-db  # planted scenarios + human-approval and audit-log guarantees

## Database

One Postgres database with pgvector holds business data, tickets, RAG chunks, the trust layer and eval results. No separate vector DB: at this scale pgvector is fast enough and it is one fewer system to secure and pay for. Two choices worth knowing:

- `proposed_actions` is the human-in-the-loop gate, enforced by database constraints. Agents can only propose; nothing reaches approved or executed without a named human, and an idempotency key blocks duplicate refunds.
- `audit_log` is append-only and records model, prompt version, tokens, cost and latency per step, so cost per ticket is one query.

Triage outputs two separate axes: priority (P1 to P4, how fast, drives the SLA) and risk tier (who approves). Details, planted scenarios and tradeoffs: docs/database.md.

## Knowledge agent (RAG)

Finds the knowledge-base sections a reply must cite, or says "I don't know". One chunk per numbered KB section, so every chunk is a citation key (`POL-004§2`). Hybrid keyword plus vector search runs in one Postgres query, and superseded policies are excluded in a database view. The triage category adds the policies that always apply (for example the approval matrix for any refund). Claude Haiku 5.5 then reranks and decides whether the KB answers the ticket at all. Cost is about $0.47 per 1,000 tickets, at 1.2 s p50. Design and tradeoffs: [ADR 0010](docs/adr/0010-knowledge-agent-v1.md). Code: [agents/knowledge](agents/knowledge/README.md). Run it with `make kb-ingest eval-knowledge`.

See docs/architecture.md, docs/scope.md, docs/build-vs-buy.md, docs/threat-model.md.
