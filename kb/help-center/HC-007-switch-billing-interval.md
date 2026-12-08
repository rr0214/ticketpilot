---
id: HC-007
title: Switch an end customer's subscription between monthly and annual
type: how-to
audience: customer
status: current
version: 2
effective_date: 2026-03-10
owner: Product Support
use_cases: [9]
related: [HC-005, API-004, API-005, TS-002, KI-001]
---

# Switch an end customer's subscription between monthly and annual

## 1. How to switch

In the Dashboard, open the subscription and click **Actions → Change billing interval**. With the API, update the subscription's price to a price with the new interval (`PATCH /v1/subscriptions/{id}` with the new `price`). See API-004 section 3.

## 2. What happens on the switch date

- The billing anchor moves to the switch date.
- Ledgerly invoices the end customer **immediately** for the new interval, whatever the proration mode (HC-005 section 5).
- Unused time on the old interval appears as a credit line on that new invoice.

## 3. Bulk switches

To move many subscriptions to annual at once, use **Billing → Bulk actions → Change interval** (up to 500 subscriptions per run) or script the API. Before a bulk switch, check that your webhook endpoints are on API version **2025-06-01 or later**. See section 4.

## 4. Webhook events after a switch

On API version 2025-06-01 and later, invoices created by an interval switch and every later renewal send the usual `invoice.*` events (`invoice.created`, `invoice.finalized`, `invoice.paid`).

Endpoints pinned to an **older** API version behave differently. See KI-001 before switching subscriptions to annual if your integration depends on `invoice.*` webhooks.

## 5. Switching back

Switching from annual to monthly mid-term is not allowed. The change is scheduled for the end of the annual term.
