---
id: HC-007
title: Switch an end customer's subscription between monthly and annual
type: how-to
audience: customer
status: current
version: 2
effective_date: 2026-03-10
owner: Product Support
use_cases: [3]
related: [HC-005, API-004, HC-006]
---

# Switch an end customer's subscription between monthly and annual

## 1. How to switch

In the Dashboard, open the subscription and click **Actions → Change billing interval**. With the API, update the subscription's price to a price with the new interval (`PATCH /v1/subscriptions/{id}` with the new `price`). See API-004 section 3.

## 2. What happens on the switch date

- The billing anchor moves to the switch date.
- Ledgerly invoices the end customer **immediately** for the new interval, whatever the proration mode (HC-005 section 5).
- Unused time on the old interval appears as a credit line on that new invoice.

## 3. Bulk switches

To move many subscriptions to annual at once, use **Billing → Bulk actions → Change interval** (up to 500 subscriptions per run) or script the API.

## 4. Not the same as switching your Ledgerly plan

This article is about your end customers' subscriptions. Switching the plan **your company** pays Ledgerly for from monthly to annual is done in **Settings → Plan** (HC-006) and has a known side effect on webhooks (TS-002).

## 5. Switching back

Switching from annual to monthly mid-term is not allowed. The change is scheduled for the end of the annual term.
