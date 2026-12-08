---
id: HC-010
title: Update the payment method for Ledgerly fees
type: how-to
audience: customer
status: current
version: 2
effective_date: 2026-02-01
owner: Product Support
use_cases: []
related: [POL-006, TS-005]
---

# Update the payment method for Ledgerly fees

## 1. Steps

Owners and Billing Admins go to **Settings → Billing → Payment method** and add a card or US bank account (ACH). The new method is used for the next charge. To retry a failed invoice now, open it and click **Pay now**.

## 2. Bank transfers

Enterprise accounts can pay by wire transfer against invoices with net-30 terms. Growth and Starter accounts must pay by card or ACH.

## 3. ACH timing

ACH payments take 3 to 5 business days to settle. An ACH payment shows as `processing` until then. A `processing` payment is not a duplicate of a later card payment until both have succeeded (see POL-004 section 2).
