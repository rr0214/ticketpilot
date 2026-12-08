---
id: RB-003
title: Billing dispute workflow
type: runbook
audience: internal
status: current
version: 2
effective_date: 2026-09-01
owner: Billing Operations
use_cases: [7, 8]
related: [POL-001, POL-004, POL-005, POL-010]
---

# Billing dispute workflow

## 1. Gather facts before policy

Pull, with read-only tools: the account's charges for the last 90 days (ID, amount, status, invoice, created time, card last 4), refunds and credits already issued, the cancellation record if any, and the requester's role.

## 2. Classify the dispute

| What the merchant says | Policy |
|---|---|
| "I was charged twice" | POL-004 |
| "I was charged after I cancelled" | POL-005 |
| "I want a refund" (no error claimed) | POL-001 |
| "My card was charged but my customer's invoice..." | Not a Ledgerly fee dispute. Product question. |

## 3. Propose, don't execute

Create a typed proposal (for example `refund(charge_id, amount, reason)` or `credit(account_id, amount, reason, expires)`) with the evidence and the policy section that justifies it. The approver level comes from POL-010.

## 4. Chargebacks

If the merchant has already filed a chargeback with their bank (`charge.dispute.created`), do **not** also issue a refund; that would pay twice. Route to Billing Operations.
