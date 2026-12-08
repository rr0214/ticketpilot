---
id: API-004
title: Subscriptions API
type: api-reference
audience: customer
status: current
version: 3
effective_date: 2026-06-01
owner: Developer Experience
use_cases: [1, 3, 9]
related: [HC-002, HC-005, HC-007]
---

# Subscriptions API

## 1. Endpoints

| Method and path | Purpose |
|---|---|
| `GET /v1/subscriptions/{id}` | Retrieve a subscription. |
| `PATCH /v1/subscriptions/{id}` | Update price, quantity, coupon, or cancellation settings. |
| `DELETE /v1/subscriptions/{id}` | Cancel immediately. |

## 2. Change price or quantity

Send the new `price` or `quantity`. Control proration with `proration_behavior`: `create_prorations` (default), `always_invoice`, or `none` (HC-005).

## 3. Change interval

Send a `price` whose `interval` differs from the current one. Interval changes always invoice immediately (HC-005 section 5, HC-007).

## 4. Coupons

Send `coupon` or `promotion_code`. The API replaces any existing coupon without a warning (HC-002 section 5). Send `coupon: ""` to remove a coupon.

## 5. Cancellation

Send `cancel_at_period_end: true` to cancel at the end of the period, or call `DELETE` to cancel now.
