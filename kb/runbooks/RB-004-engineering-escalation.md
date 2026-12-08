---
id: RB-004
title: Escalating integration bugs to engineering
type: runbook
audience: internal
status: current
version: 2
effective_date: 2026-07-01
owner: Support Operations
use_cases: [9, 10]
related: [RB-001, KI-001]
---

# Escalating integration bugs to engineering

## 1. Before escalating

Check the known issues (`KI-` docs). If the ticket matches a known issue, follow its workaround and link the ticket to the issue instead of opening a new engineering ticket.

## 2. What an escalation must include

- Merchant account ID and plan.
- Exact endpoint, API version (account default and webhook endpoint version) and mode (live or test).
- 3 or more `request_id`s or event IDs.
- What the investigation already ruled out.
- Business impact: number of affected invoices or end customers, and amount.

## 3. Read-only investigation

The investigation step may read logs, webhook delivery attempts, event history and object state. It may not change endpoints, replay events or edit invoices; those are proposals for a person to approve.
