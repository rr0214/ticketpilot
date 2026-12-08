---
id: POL-009
title: Correcting finalized invoices (void, credit note, reissue)
type: policy
audience: internal
status: current
version: 2
effective_date: 2026-04-01
owner: Billing Operations
use_cases: [1, 9]
related: [HC-011, TS-003, POL-010]
---

# Correcting finalized invoices (void, credit note, reissue)

This policy covers correcting invoices a merchant sent to its **end customers** through Ledgerly, when Support helps or acts on the merchant's behalf.

## 1. Authorization

Support may correct a merchant's end-customer invoices only with written authorization from the merchant's Owner or a Billing Admin (POL-008). Otherwise, give the merchant the steps and let them do it.

## 2. Choose the method by status

| Invoice status | Method |
|---|---|
| `draft` | Edit the draft. |
| `open` | **Void** the invoice and create a corrected one (void and reissue). |
| `paid` | Issue a **credit note** for the incorrect amount. A paid invoice **cannot be voided**. |
| `void`, `uncollectible` | No change. Create a new invoice if money is still owed. |

## 3. Credit notes

A credit note reduces the amount of an `open` or `paid` invoice. For a `paid` invoice, the credit note's amount goes to the end customer's credit balance, or is refunded to their payment method if the merchant chooses "Refund."

## 4. Bulk corrections

Correcting **more than 10 invoices** or more than **$10,000** in total in one request is a bulk correction. Bulk corrections need:
- a root cause confirmed by Engineering or by an investigation with evidence, and
- approval by a Billing Team Lead (POL-010).

Fix the root cause first. Correcting invoices while the cause is still active creates more wrong invoices.
