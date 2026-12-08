---
id: KI-001
title: "Known issue: interval changes on legacy API versions send schedule events instead of invoice events"
type: known-issue
audience: internal
status: current
version: 2
effective_date: 2026-11-20
owner: Developer Experience
use_cases: [9]
related: [TS-002, TS-003, HC-007, API-001, API-006]
---

# Known issue: interval changes on legacy API versions send schedule events instead of invoice events

## 1. Status

Open. Engineering ticket ENG-4471. Will not be fixed on legacy versions; the fix is to move to API version 2025-06-01 or later. Customer-facing guidance is in TS-002.

## 2. Affected configurations

Webhook endpoints pinned to API version **2024-03-15 or 2023-08-01**, on accounts that change end-customer subscriptions from monthly to annual (or any interval change). Roughly 140 merchants have at least one affected endpoint.

## 3. Behavior

After an interval change, Ledgerly moves the subscription onto a subscription schedule. For every invoice the schedule generates:
- endpoints on legacy versions receive `subscription_schedule.invoice_generated` **instead of** `invoice.created`;
- `invoice.finalized` and `invoice.paid` are still sent.

So the merchant sees "invoice webhooks stopped," but only `invoice.created` is missing, and only for switched subscriptions. The endpoint is not disabled.

## 4. Impact to look for

Merchants who add custom lines (tax, fees) during the 1-hour draft window miss them, so those invoices finalize with **wrong totals**. List affected invoices per switched subscription with `GET /v1/invoices?subscription=...&created[gte]=<switch date>` (API-003) and compare each total against the merchant's expected tax lines.

## 5. Fix and recovery (proposals need approval)

1. Merchant creates a new webhook endpoint on 2025-06-01 or later (TS-002 section 4).
2. Replay the missed schedule events if within 30 days (only useful for invoices still in `draft`).
3. Correct finalized invoices under POL-009. More than 10 invoices is a bulk correction and needs Billing Team Lead approval.

## 6. Do not

- Do not tell the merchant the endpoint was disabled; it was not.
- Do not re-enable or recreate endpoints on the merchant's behalf.
