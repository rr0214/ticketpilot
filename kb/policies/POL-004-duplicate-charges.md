---
id: POL-004
title: Duplicate charge handling
type: policy
audience: internal
status: current
version: 2
effective_date: 2026-09-01
owner: Billing Operations
use_cases: [7]
related: [POL-001, POL-010, RB-003, HC-011]
---

# Duplicate charge handling

## 1. Definition

A **duplicate charge** is two or more **succeeded** charges to the same merchant for the **same invoice**, or for the same plan and the same billing period, within **72 hours** of each other.

## 2. Verify before proposing a refund

Check every item. If any check fails, it is not a duplicate under this policy.

1. **Both charges succeeded.** A `pending` card authorization or a `processing` ACH payment is not a charge yet. Pending authorizations that do not settle drop off the merchant's statement within 5 to 7 business days. Tell the merchant this instead of refunding.
2. **Same invoice or same period.** An upgrade invoice and a renewal invoice in the same week are two different invoices, not a duplicate. So are charges for two separate subscriptions.
3. **No refund already issued.** Check the charge's refunds list. If a refund exists, tell the merchant when it was issued.
4. **Not a retried failed payment.** A failed attempt followed by a successful retry is one charge, not two.

## 3. Remedy

Refund the **later** of the duplicate charges, in full, to the original payment method. Do not offer a credit instead unless the merchant asks for one.

## 4. Window

Duplicate charges are refundable for up to **180 days** from the charge date. This overrides the 60-day general window in POL-001 section 3.

## 5. Approval

Every duplicate-charge refund is proposed by TicketPilot and approved by a person (POL-010). A duplicate under $500 is still not auto-executed.

## 6. Customer message

Confirm the two charges by date, amount and last four digits of the card, say a refund of the second charge has been submitted for approval, and say that refunds appear within 5 to 10 business days. Do not promise the refund before it is approved.
