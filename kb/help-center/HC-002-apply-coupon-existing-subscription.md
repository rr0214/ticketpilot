---
id: HC-002
title: Apply a coupon to an existing subscription
type: how-to
audience: customer
status: current
version: 3
effective_date: 2026-05-15
owner: Product Support
use_cases: [1]
related: [HC-003, HC-005, POL-009, API-004]
---

# Apply a coupon to an existing subscription

## 1. Who can do this

Owners and Billing Admins can apply a coupon to an end customer's existing subscription. Finance Viewers and Developers cannot (see HC-001). Developers can do it through the API (section 3).

## 2. Apply a coupon in the Dashboard

1. Go to **Customers** and open the end customer.
2. Under **Subscriptions**, open the subscription.
3. Click **Actions → Apply coupon**.
4. Choose the coupon (or type a promotion code) and click **Apply**.

The coupon appears on the subscription with its remaining duration.

## 3. Apply a coupon with the API

Send `PATCH /v1/subscriptions/{subscription_id}` with the body `{"coupon": "SPRING25"}`. To apply a promotion code instead, send `{"promotion_code": "promo_..."}`. See API-004 section 4.

## 4. When the discount takes effect

A coupon applied to an existing subscription takes effect on the **next invoice** the subscription generates. It does **not** change invoices that are already finalized or paid, and it does not change the current open invoice.

If the end customer needs the discount on an invoice that has already been finalized, issue a credit note on that invoice instead (see POL-009 section 3 and HC-011 section 5). Applying the coupon alone will not reduce it.

## 5. One coupon per subscription

A subscription can hold only **one** coupon at a time. Applying a new coupon **replaces** the existing one, and any remaining duration on the old coupon is lost. Ledgerly shows a warning before replacing, but the API does not.

A coupon on the customer record (customer-level coupon) and a coupon on the subscription do **not** stack. If both exist, the subscription-level coupon wins and the customer-level coupon is ignored for that subscription.

## 6. Repeating coupons start counting when applied

For a coupon with `duration: repeating` (for example, 25% off for 3 months), the months count from the date the coupon is applied to the subscription, not from the date the coupon was created.

## 7. Usage-based lines

Percent-off coupons discount flat recurring line items only. They do not discount metered usage lines unless the coupon was created with `applies_to_usage: true` (see HC-003 section 3). This is the most common reason a customer says "the coupon didn't work."

## 8. Why a coupon cannot be applied

- The coupon has reached `max_redemptions`.
- The coupon's `redeem_by` date has passed.
- The coupon is in a different currency from the subscription (amount-off coupons only).
- The subscription is `canceled` or `incomplete_expired`.
