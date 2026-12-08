# ADR 0003: Two triage axes, priority and risk tier

- Status: Accepted
- Date: 2026-12-08

## Decision
Triage gives every ticket two labels, and the orchestrator routes on both.
- **Priority sets speed (SLA):** P1 critical or outage, respond within 15 minutes and page on-call. P2 high, 1 to 4 hours. P3 normal, 1 business day. P4 low or how-to, 2 business days.
- **Risk tier sets who approves:** low means the AI drafts and an agent glances; medium and high mean a human must approve the action.

Target: P1 recall of about 100%.

## Why
Speed and risk do not move together. "Refund $480" is P3 but high risk: not urgent, but it needs approval. "API returning 500s" is P1 but low action risk: very urgent, yet the AI only escalates. Merging them either slows safe tickets or rushes risky ones. A missed outage is the worst failure and over-flagging P1 is cheap, so P1 is optimized for recall.

## Alternative rejected
A single combined severity scale.

## Consequences
- Two columns on `triage_results` and two labels per golden-set ticket.
- SLA targets live in `sla_policies` as data, not code.
