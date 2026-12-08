---
id: API-002
title: Errors, retries, rate limits and idempotency
type: api-reference
audience: customer
status: current
version: 4
effective_date: 2026-06-01
owner: Developer Experience
use_cases: [10]
related: [TS-004, RB-002]
---

# Errors, retries, rate limits and idempotency

## 1. Error format

Errors return JSON: `{"error": {"type": "...", "code": "...", "message": "...", "request_id": "req_..."}}`. Always include the `request_id` when contacting Support.

## 2. Status codes

| Code | Meaning | Retry? |
|---|---|---|
| 400 | Invalid request | No. Fix the request. |
| 401 | Missing or invalid key | No |
| 402 | Payment failed, or `account_suspended` (POL-006) | No |
| 403 | `insufficient_scope` | No |
| 404 | Not found | No |
| 409 | Idempotency key reused with different parameters | No |
| 429 | Rate limited | Yes, after `Retry-After` |
| 500 | Ledgerly internal error | Yes, with backoff |
| 502, 503 | Temporary unavailability | Yes, with backoff |

## 3. Retrying safely

Retry 429, 500, 502 and 503 with exponential backoff and jitter (for example 1s, 2s, 4s, 8s, 16s), up to 5 attempts. For any request that creates or changes something (POST, PATCH), send an `Idempotency-Key` header so a retry cannot create a duplicate. Idempotency keys are stored for **24 hours**.

A 500 on a POST **may have succeeded**. Retry with the same idempotency key rather than a new one, or check whether the object exists first.

## 4. Rate limits

| Plan | Live mode | Test mode |
|---|---|---|
| Starter and Growth | 100 requests per second | 25 per second |
| Enterprise | 500 requests per second | 25 per second |

List endpoints (`GET /v1/invoices` and similar) count 5 times against the limit.
