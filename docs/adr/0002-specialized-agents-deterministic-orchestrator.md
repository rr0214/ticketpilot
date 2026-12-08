# ADR 0002: Specialized agents under a deterministic code orchestrator

- Status: Accepted (locked; changes need Rebecca's approval)
- Date: 2026-12-08

## Decision
Five specialized agents (Triage, Knowledge, Drafting, Action, Investigation), each with its own prompt, model and eval, run under an orchestrator that is a code state machine with no LLM. The orchestrator routes on priority and risk tier, runs the steps, enforces gates, retries and logs everything. Only the Investigation agent runs an agentic loop, with read-only tools and a step budget.

Flow: ingest and guard (PII redaction, ticket text marked as untrusted data) → orchestrator → Triage → Knowledge (RAG) → Drafting → Action (proposals) or Investigation (loop) → approval gate → audit log and eval harness.

## Why
- Control flow must be auditable when money moves. Code owns the control flow; models own the content.
- Separate agents get separate evals, so a regression points to one component ("triage is at 96%, groundedness is at 91%, fix groundedness").
- Autonomy goes only where it earns its cost and latency: investigation, where the next step depends on what the last tool returned.
- The worst case of a model error is a bad proposal, never an executed action.
- Follows the workflow-first guidance in Anthropic's "Building Effective Agents", and matches how help desks already route work with rules.

## Alternative rejected
- An LLM orchestrator over multiple agents: non-deterministic routing, harder to audit, more tokens per ticket.
- One big prompt: cheaper to start, but one eval for everything, so you cannot tell which capability regressed.

## Consequences
- More components to build and evaluate, but each is small and testable.
- Most tickets take a fixed, predictable path, which keeps latency and cost per ticket bounded.

## Revisit trigger
If a category of tickets needs multi-step reasoning that a fixed path cannot express, extend the Investigation agent rather than make the orchestrator agentic.
