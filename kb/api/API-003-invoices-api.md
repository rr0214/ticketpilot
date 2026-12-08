---
id: API-003
title: Invoices API
type: api-reference
audience: customer
status: current
version: 3
effective_date: 2026-06-01
owner: Developer Experience
use_cases: [2, 9, 10]
related: [HC-004, HC-011, POL-009]
---

# Invoices API

## 1. Endpoints

| Method and path | Purpose |
|---|---|
| `POST /v1/invoices` | Create an invoice for an end customer. Send an `Idempotency-Key` (API-002 section 3). |
| `GET /v1/invoices` | List invoices. Filters: `customer`, `subscription`, `status`, `created[gte]`, `created[lte]`. |
| `GET /v1/invoices/{id}` | Retrieve an invoice. |
| `POST /v1/invoices/{id}/finalize` | Finalize a draft now. |
| `POST /v1/invoices/{id}/void` | Void an `open` invoice. Returns 400 for `paid` invoices. |
| `POST /v1/credit_notes` | Create a credit note on an `open` or `paid` invoice. |

## 2. Pagination

List endpoints return up to 100 objects per page. Use `starting_after` with the last object's ID to get the next page. To export every invoice, page until `has_more` is `false`. There is no 12-month limit in the API (unlike the Dashboard export in HC-004).

## 3. Amounts

All amounts are integers in the currency's **minor unit** (cents for USD). `48000` means $480.00.

## 4. Key fields

`status`, `amount_due` (named `amount` before API version 2026-11-01, see API-001 section 4), `billing_reason` (`subscription_create`, `subscription_cycle`, `subscription_update`, `manual`), `subscription`, `lines`, `total`, `amount_paid`, `finalized_at`.
