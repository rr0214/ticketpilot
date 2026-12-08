---
id: TS-005
title: Payment declined for Ledgerly fees
type: troubleshooting
audience: customer
status: current
version: 2
effective_date: 2026-06-01
owner: Product Support
use_cases: []
related: [HC-010, POL-006]
---

# Payment declined for Ledgerly fees

## 1. Common decline reasons

`insufficient_funds`, `expired_card`, `do_not_honor` (the bank declined without a reason; the merchant must call the bank), and `authentication_required` (the card needs 3-D Secure; pay the invoice from the Dashboard to complete it).

## 2. What to do

Update the payment method (HC-010) and click **Pay now** on the open invoice. Ledgerly also retries automatically on the schedule in POL-006 section 1.
