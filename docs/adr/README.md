# Architecture decision records

One file per major design decision. Each ADR gives the **Decision**, then **Why**, then the **Alternative rejected**, plus the tradeoff and what would make us revisit it.

The source of truth is the decision log in *TicketPilot: Source of Truth* (Google Doc, owned by Rebecca). These ADRs mirror it in the repo so a reviewer can see the "why" next to the code. If the two ever disagree, the doc wins and the ADR is updated.

Not to be confused with `docs/decision-log.md`, which records *measured* system changes (eval before and after on a frozen test set).

Status values: **Accepted** (in the source-of-truth decision log), **Proposed**, **Superseded**.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-ledgerly-scenario.md) | Scenario: Ledgerly, a fictional billing platform | Accepted (2026-12-08) |
| [0002](0002-specialized-agents-deterministic-orchestrator.md) | Specialized agents under a deterministic code orchestrator; only Investigation loops | Accepted (2026-12-08) |
| [0003](0003-two-axis-triage.md) | Two triage axes: priority P1 to P4 (speed) and risk tier (who approves) | Accepted (2026-12-08) |
| [0004](0004-agents-propose-humans-approve.md) | Agents propose, humans approve anything that moves money; gate lives in code | Accepted (2026-12-08) |
| [0005](0005-postgres-pgvector.md) | One Postgres with pgvector on Supabase or Neon | Accepted (2026-12-08) |
| [0006](0006-schema-trust-layer.md) | Schema with a trust layer (`proposed_actions`, `audit_log`) and eval tables | Accepted (2026-12-08) |
| [0007](0007-hybrid-retrieval-cite-or-abstain.md) | Hybrid retrieval (BM25 plus embeddings, reranker), cite or say "I don't know" | Accepted (2026-12-08) |
| [0008](0008-right-sized-models.md) | Right-size the model per agent; prompt caching on policy docs | Accepted (2026-12-08) |
| [0009](0009-evals-as-release-gates.md) | Evals (golden set plus red-team set) are release gates | Accepted (2026-12-08) |
| [0010](0010-knowledge-agent-v1.md) | Knowledge agent v1: section chunks, local embedder, hybrid + category pins, Haiku reranker that also abstains | Accepted (2026-12-08) |
| [0011](0011-orchestrator-v1.md) | Orchestrator v1: ordered rule table in code, plan step before any money model, knowledge and action in parallel, fail closed | Proposed (2026-12-09) |
| [0012](0012-mcp-connector.md) | MCP connector: second surface with 3 read tools + run pipeline, no approve or execute; per-client tool allowlist, default deny, every call audited | Proposed (2026-12-10) |
| [0013](0013-investigation-agent-v1.md) | Investigation agent v1: the only loop, 7 read-only lookups bound to the sender, 6-lookup and 5-cent limits ending in "I don't know", code-checked findings, Haiku | Proposed (2026-12-10) |
| [0014](0014-executor-exactly-once.md) | Executor v1: plain code carries out approved actions exactly once (write-ahead claim, idempotency key, lease), kill switches | Proposed (2026-12-10) |
| [0015](0015-end-labels-recheck-alerts.md) | Three end labels decided by code, $0 recheck of blocked tickets, timestamped evidence, deadline alerts | Proposed (2026-12-23) |
| [0016](0016-bug-handoff.md) | Bug handoff: code links a ticket to a logged bug only on the same specific error code, everything else goes to Sam; counts are counted, never stored | Proposed (2026-12-28) |

## Open questions (not yet decided)

Carried over from the earlier architecture proposal. Each becomes an ADR only once it is decided and logged in the source-of-truth doc.

- **Model access:** one thin wrapper with model ids in `config/models.yaml`, behind a gateway (OpenRouter) or direct provider APIs. Gateway risk: provider features such as prompt caching (ADR 0008) may be limited.
- **Eval tooling:** Promptfoo as the CI gate with Phoenix for error analysis (leaned toward earlier), versus a single tool.
- **Tracing:** OpenTelemetry (OpenInference conventions) with Phoenix or Langfuse as the backend. `audit_log` (ADR 0006) already covers the audit trail either way.
- **Prompts as versioned files:** prompt files in the repo, with every trace and eval result recording the prompt hash.
- **App service:** Python (FastAPI) service for the orchestrator. (Today the orchestrator is a Python module and CLI, `python -m orchestrator`; ADR 0011.)
