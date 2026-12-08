---
id: HC-011
title: Understanding an invoice
type: how-to
audience: customer
status: current
version: 3
effective_date: 2026-05-01
owner: Product Support
use_cases: [2, 7, 9]
related: [HC-005, POL-009, API-003]
---

# Understanding an invoice

## 1. Invoice statuses

| Status | Meaning | Can it be edited? |
|---|---|---|
| `draft` | Being prepared. Ledgerly finalizes drafts about 1 hour after creation. | Yes |
| `open` | Finalized and awaiting payment. | No. Void it or issue a credit note. |
| `paid` | Paid in full. | No. Issue a credit note. |
| `void` | Cancelled. Not collectable. | No |
| `uncollectible` | Written off. | No |

## 2. The one-hour draft window

Ledgerly finalizes a draft invoice about **1 hour** after it is created. During that hour, integrations can add or change line items (for example, custom tax lines) by listening for the `invoice.created` webhook. If that webhook is not received, the invoice finalizes without those changes. See TS-003.

## 3. Line items

Invoices show recurring lines, metered usage lines, proration lines (marked "Unused time on..." and "Remaining time on..."), discounts and tax.

## 4. Two charges for the same amount

Two charges for the same amount are not always duplicates. Common legitimate causes are an upgrade invoice plus a regular renewal in the same week, two subscriptions on one account, or a `processing` ACH payment followed by a card payment. See POL-004.

## 5. Correcting an invoice

Finalized invoices cannot be edited. To reduce or correct one, void it (if it is `open`) or issue a credit note (if it is `paid` or `open`). See POL-009.
