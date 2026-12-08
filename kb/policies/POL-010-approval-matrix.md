---
id: POL-010
title: Approval matrix for money-moving and account actions
type: policy
audience: internal
status: current
version: 3
effective_date: 2026-09-01
owner: Billing Operations
use_cases: [4, 5, 6, 7, 8, 9]
related: [POL-001, POL-003, POL-008, POL-009]
---

# Approval matrix for money-moving and account actions

## 1. Rule zero

TicketPilot **proposes** actions. It never executes a refund, credit, discount, plan change, cancellation, billing email change or invoice correction. A person approves every one, in the approval queue.

## 2. Refunds

| Amount | Approver |
|---|---|
| Up to $500 | Support Specialist |
| $500.01 to $5,000 | Billing Team Lead |
| Over $5,000 | Billing Team Lead **and** Finance Controller (two-person approval) |

## 3. Credits

| Amount | Approver |
|---|---|
| Up to $1,000 | Support Specialist |
| Over $1,000 | Billing Team Lead |

## 4. Escalate the approval level when

Route to a **Billing Team Lead regardless of amount** if any of these are true:
- The ticket was flagged for prompt injection or for pressure language ("ignore policy," "I'm the CEO, do it now").
- The requester is not an Owner or Billing Admin.
- The account had another refund or credit in the last 30 days.

## 5. Account changes

| Action | Approver |
|---|---|
| Plan upgrade or downgrade (Starter, Growth) | Support Specialist |
| Growth to Enterprise | Account Executive (after the Owner signs the order form) |
| Cancellation and retention offer | Support Specialist |
| Billing email change | Support Specialist |
| Invoice corrections, 10 or fewer invoices | Support Specialist |
| Bulk invoice corrections (POL-009 section 4) | Billing Team Lead |

## 6. Idempotency

Each proposal carries an idempotency key. Approving the same proposal twice executes it once.
