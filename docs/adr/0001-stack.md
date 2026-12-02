# ADR 0001: Stack

Status: Proposed (decided by Rebecca on 2026-12-02, awaiting Kiran's confirmation)

## Context
We need a stack where the evals, retrieval, agent loop and MCP server are easy to test and defend in a technical interview. The UI is the least important part.

## Options considered
- A. Lovable plus Supabase Edge Functions: fastest demo, but serverless cold starts, awkward multi-step agent loop and testing, generated code harder to defend.
- B. Python service plus Supabase Postgres: one testable codebase for orchestrator, retrieval and MCP server. Supabase provides database, login and row level security. Thin UI on top.
- C. All TypeScript: one language, strong MCP support, but slower for eval and data work.

## Decision
B. Python service (FastAPI) for the orchestrator, retrieval and MCP server. Supabase Postgres with row level security on every table. A thin UI is generated last.

## Consequences
- Always-on hosting avoids cold start latency against the 3 second triage target. Costs a few dollars per month (to be measured).
- Two moving parts (service and database) instead of one.
- Evals and MCP server share code with the app, so tests cover the real path.

## Revisit trigger
If hosting cost or deployment effort becomes a blocker, or Kiran's strengths make option C clearly faster.
