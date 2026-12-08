# Orchestrator — not built yet (week 4)

A plain-code state machine with **no LLM calls**. It calls the agents in order, routes on triage's two axes
(priority sets the SLA, risk tier sets who approves), enforces the approval gate, retries, and writes the audit log.
Keeping control flow in code is what makes it auditable when money moves, and keeps a model error to a bad proposal, never an executed action.

## Built so far

- `approval_gate.py`: the human approval gate the console calls (`list_pending`, `approve`, `decline`). Only `human:` approvers, POL-010 roles, two different people above $5,000, preconditions confirmed by the approver, a reason on every decline, every decision in `audit_log`. Database triggers in `supabase/migrations/20261208100000_action_agent.sql` enforce the same rules, so a bug here still cannot approve a proposal.
