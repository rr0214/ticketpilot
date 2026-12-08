---
id: POL-005
title: Charges after cancellation
type: policy
audience: internal
status: current
version: 2
effective_date: 2026-09-01
owner: Billing Operations
use_cases: [8]
related: [HC-008, POL-001, POL-003, POL-010]
---

# Charges after cancellation

## 1. First, find what kind of cancellation it was

Look at the account's cancellation record: `cancel_at_period_end` (end of term) or `canceled_immediately`, and the timestamp it was submitted.

## 2. Expected charges (no remedy)

These are legitimate and should be explained, not reversed:

- **Arrears billing:** usage and platform fees for the final period, billed up to **35 days** after the term ends (HC-008 section 2).
- A plan fee for a term that started **before** the cancellation was submitted.

## 3. Charges that need a remedy

- A renewal charge where the cancellation was submitted **at least 24 hours before** renewal. This is a Ledgerly billing error.
- A renewal charge where the cancellation was submitted **less than 24 hours before** renewal and the renewal invoice had already finalized. This is not an error, but Ledgerly remedies it once per account as goodwill.
- Any plan fee charged after an immediate cancellation.

## 4. Default remedy: account credit

The default remedy is an **account credit** for the full amount of the incorrect charge. Credits for billing errors never expire (POL-003 section 2), so the merchant keeps the value if they return.

## 5. When to refund instead

Refund to the original payment method instead of crediting only if **both** are true:
- the merchant explicitly asks for money back, **and**
- the merchant has **no** other active Ledgerly subscriptions (the account is fully closed).

The refund window in POL-001 applies (180 days for billing errors, 60 days for goodwill cases).

## 6. Approval

All credits and refunds under this policy need a human approver (POL-010).
