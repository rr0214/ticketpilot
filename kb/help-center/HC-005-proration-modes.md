---
id: HC-005
title: Proration modes when a plan changes mid-cycle
type: how-to
audience: customer
status: current
version: 3
effective_date: 2026-04-01
owner: Product Support
use_cases: [3, 9]
related: [HC-006, HC-007, API-004, TS-003]
---

# Proration modes when a plan changes mid-cycle

## 1. What proration is

When an end customer's subscription changes price in the middle of a billing period (an upgrade, a downgrade, or a quantity change), proration charges or credits the difference for the time left in the period. Ledgerly calculates proration to the second.

## 2. The three proration modes

Set the mode with the `proration_behavior` parameter on the change, or in **Settings → Billing → Default proration**.

| Mode | What happens | When to use |
|---|---|---|
| `create_prorations` (default) | Ledgerly adds proration line items (a charge for the new price, a credit for unused time on the old price) to the **next** invoice. Nothing is charged today. | Most upgrades and downgrades. |
| `always_invoice` | Ledgerly creates proration line items and **invoices them immediately**. | When you want to collect the upgrade difference now. |
| `none` | No proration. The new price starts at the next billing period; the current period stays at the old price. | Grandfathering, or changes you don't want to bill for. |

## 3. Worked example

An end customer is on a $300/month plan billed on the 1st. On the 16th of a 30-day month they upgrade to $600/month.

- `create_prorations`: the next invoice on the 1st has $600 (next month) + about $300 for the upgrade for the remaining 15 days, minus about $150 credit for unused time on the old plan. Net about $750.
- `always_invoice`: an invoice for about $150 (that is, $300 − $150) is created and charged on the 16th; the next invoice on the 1st is $600.
- `none`: the next invoice is $600. The 15 days at the higher plan are not charged.

## 4. Downgrades create credits, not refunds

A downgrade with `create_prorations` or `always_invoice` produces a negative proration line. That credit is applied to the end customer's next invoice or credit balance. It is **never** refunded to the card automatically. To return money to the card, issue a refund on the original payment separately.

## 5. Billing interval changes ignore the proration mode

Changing a subscription's **interval** (for example, monthly to annual) always resets the billing anchor to the change date and **invoices immediately**, regardless of `proration_behavior`. Unused time on the old interval is credited on that new invoice. See HC-007.

## 6. Proration and coupons

Proration lines are discounted by the subscription's coupon only if the coupon is still active on the date of the change.
