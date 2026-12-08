---
id: HC-003
title: Create and manage coupons and promotion codes
type: how-to
audience: customer
status: current
version: 2
effective_date: 2026-05-15
owner: Product Support
use_cases: [1]
related: [HC-002]
---

# Create and manage coupons and promotion codes

## 1. Coupons versus promotion codes

A **coupon** defines the discount (for example, 20% off for 3 months). A **promotion code** is a customer-facing code (for example, `WELCOME20`) that points at a coupon. One coupon can have many promotion codes, each with its own limits.

## 2. Coupon fields

| Field | Meaning |
|---|---|
| `percent_off` or `amount_off` | The discount. Amount-off coupons need a `currency`. |
| `duration` | `once` (next invoice only), `repeating` (with `duration_in_months`), or `forever`. |
| `max_redemptions` | Total number of times the coupon can be applied across all customers. |
| `redeem_by` | Last date the coupon can be applied. It does not end discounts already applied. |
| `applies_to_usage` | If `true`, a percent-off coupon also discounts metered usage lines. Default `false`. |

## 3. Discounting usage-based prices

By default a coupon only discounts flat recurring prices. Set `applies_to_usage: true` at creation time to discount metered usage as well. This field cannot be changed after the coupon is created, so create a new coupon if needed.

## 4. Editing and deleting coupons

Only a coupon's name can be edited. To change the discount, create a new coupon. Deleting a coupon stops new redemptions but does not remove it from subscriptions that already have it.
