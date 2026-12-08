---
id: TS-004
title: Getting 500 errors from the API
type: troubleshooting
audience: customer
status: current
version: 3
effective_date: 2026-06-01
owner: Developer Experience
use_cases: [10]
related: [API-002, RB-001, RB-002]
---

# Getting 500 errors from the API

## 1. Check the status page

Go to `status.ledgerly.example`. If there is an active incident for the API, Ledgerly is already working on it. Subscribe to updates there.

## 2. Retry safely

500, 502 and 503 errors are usually temporary. Retry with exponential backoff and the **same** `Idempotency-Key` (API-002 section 3). A 500 on a POST may have succeeded, so do not retry with a new key.

## 3. If the errors continue

Contact Support with:
- the endpoint and method (for example `POST /v1/invoices/{id}/finalize`)
- 3 or more `request_id` values from failed responses
- when the errors started (with time zone)
- whether test mode is also affected

## 4. Errors that look like 500s but are not

- `402 account_suspended`: the Ledgerly account has unpaid fees (POL-006).
- `429`: rate limiting (API-002 section 4). Bulk exports that page through invoices quickly often hit this.
