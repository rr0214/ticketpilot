---
id: POL-006
title: Dunning and failed payments
type: policy
audience: internal
status: current
version: 3
effective_date: 2026-06-01
owner: Billing Operations
use_cases: [5]
related: [HC-010, TS-005, POL-007]
---

# Dunning and failed payments

There are **two different dunning schedules**. Identify which one the ticket is about before answering.

## 1. Ledgerly collecting its own fees from merchants

When a merchant's payment for Ledgerly fees fails:

| Day after failure | What happens |
|---|---|
| 0 | Email to billing contact. Account shows a banner. |
| 3, 7, 14 | Automatic retries. |
| 21 | Account status becomes `past_due`. Dashboard becomes read-only for plan changes; API keeps working. |
| 30 | Account status becomes `suspended`. API requests return `402 account_suspended`. |

A merchant in `past_due` or `suspended` is **not eligible** for retention offers (POL-007) and cannot upgrade until the balance is paid.

## 2. Smart Retries for merchants' end customers (product feature)

Merchants configure how Ledgerly retries their **end customers'** failed payments in **Settings → Billing → Smart Retries**. Default: 4 retries over 14 days, timed by a model of when the card is most likely to succeed. After the last retry the subscription becomes `unpaid` or `canceled`, depending on the merchant's setting.

## 3. Do not mix them up

A merchant asking "why did my customer's subscription cancel?" is asking about section 2, not about their own Ledgerly account status.
