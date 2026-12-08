# Orchestrator — not built yet (week 4)

A plain-code state machine with **no LLM calls**. It calls the agents in order, routes on triage's two axes
(priority sets the SLA, risk tier sets who approves), enforces the approval gate, retries, and writes the audit log.
Keeping control flow in code is what makes it auditable when money moves, and keeps a model error to a bad proposal, never an executed action.
