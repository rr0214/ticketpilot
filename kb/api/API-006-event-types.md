---
id: API-006
title: Webhook event types
type: api-reference
audience: customer
status: current
version: 4
effective_date: 2026-11-01
owner: Developer Experience
use_cases: [9]
related: [API-001, API-005]
---

# Webhook event types

## 1. Invoice events

| Event | When |
|---|---|
| `invoice.created` | A draft invoice is created. The 1-hour draft window starts (HC-011 section 2). |
| `invoice.finalized` | The invoice is finalized and can no longer be edited. Most integrations sync invoice totals from this event. |
| `invoice.paid` | Payment succeeded. |
| `invoice.payment_failed` | A payment attempt failed. |
| `invoice.voided` | The invoice was voided. |

## 2. Invoice payload fields by version

On API version 2026-11-01 and later, the invoice total is in `data.amount_due` (and `data.amount_paid`). On earlier versions it is in `data.amount`. Handlers that require `amount` fail on 2026-11-01 payloads (API-001 section 4).

## 3. Subscription events

`customer.subscription.created`, `customer.subscription.updated`, `customer.subscription.deleted`.

## 4. Charge events

`charge.succeeded`, `charge.failed`, `charge.refunded`, `charge.dispute.created`.
