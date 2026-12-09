---
id: HC-018
title: Set up free trials for end customers
type: how-to
audience: customer
status: current
version: 1
effective_date: 2026-12-09
owner: Product Support
use_cases: []
related: [HC-001, HC-005, API-004]
---

# Set up free trials for end customers

## 1. Add a trial to a plan or a subscription

Owners and Billing Admins can add a free trial in two places:

- **On a price:** open the product, edit the price, and set **Trial period** in days (1 to 730). Every new subscription to that price starts with the trial.
- **On one subscription:** when creating a subscription in the Dashboard, set **Trial ends on**; through the API, pass `trial_period_days` or `trial_end` (see API-004).

No invoice is charged during the trial. Ledgerly creates a $0 invoice at the start of the trial for the record.

## 2. Trials without collecting a card upfront

In **Settings → Subscriptions → Trials**, set **Collect payment method** to **At the end of the trial**. New signups can then start a trial without entering a card.

## 3. What happens when the trial ends

- **A payment method is on file:** the subscription converts to paid automatically and the first invoice is charged on the trial end date.
- **No payment method is on file:** the result depends on the **When a trial ends without a payment method** setting on the same page: **Cancel the subscription** (the default), **Pause the subscription**, or **Create an open invoice** that the end customer pays from the hosted invoice page.

## 4. Trial reminder emails

When **Customer emails** are turned on, Ledgerly emails the end customer 7 days before the trial ends (or 1 day before, for trials shorter than 7 days), with a link to add a payment method.

## 5. Usage during a trial

Metered usage recorded during the trial is not billed. Usage billing starts from the trial end date.
