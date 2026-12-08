# ADR 0006: Schema with a trust layer and eval tables

- Status: Accepted
- Date: 2026-12-08

## Decision
Five table groups in one schema (`supabase/migrations/`, details in `docs/database.md`):
- Ledgerly mock data: `customers`, `contacts`, `invoices`, `payments`, `webhook_events`
- Workflow: `tickets`, `triage_results`, `sla_policies`
- RAG: `documents`, `doc_chunks` (keyword index plus embeddings)
- Trust layer: `proposed_actions` (the approval gate) and `audit_log` (model, prompt version, tokens, cost, latency, retrieved chunk ids for every step)
- Evals: `golden_set`, `eval_runs`

## Why
Every agent step is traceable and costed. That gives real unit economics (cost per ticket from data, not estimates), an audit trail for every money decision, and eval scores that can be shown improving over time.

## Alternative rejected
Logging to files, or relying only on an external observability tool. Files cannot be joined to tickets and approvals; an external tool alone puts the audit trail outside the database the gate lives in.

## Consequences
- `audit_log` is append-only and written by the orchestrator, not by agents.
- An external tracing tool can still be added for debugging (open question in the ADR index) without changing the audit trail.
