# Architecture decision records

Each file records one decision: context, options, recommendation, tradeoffs, revisit trigger. Status values: Proposed, Accepted, Superseded. A decision becomes Accepted when both Rebecca and Kiran approve this pull request.

| ADR | Decision | Status |
|---|---|---|
| 0001 | Stack: Python service plus Supabase Postgres | Proposed (Rebecca decided, awaiting Kiran) |
| 0002 | Model access: OpenRouter behind a thin wrapper | Proposed |
| 0003 | Retrieval: Postgres full-text first, vectors only if needed | Proposed |
| 0004 | MCP server in Python, about 8 tools, proposal-only writes | Proposed |
| 0005 | Evals: Promptfoo as CI gate, Phoenix for error analysis | Proposed (Rebecca approved two tool approach) |
| 0006 | Prompts as versioned files in the repo | Proposed |
| 0007 | Tracing: OpenTelemetry with Phoenix backend | Proposed (Rebecca approved) |

Reviewing: comment on any ADR you disagree with. Kiran, please say which language you are strongest in, since that could change ADR 0001.
