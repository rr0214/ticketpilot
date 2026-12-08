---
id: TS-003
title: Invoice amounts are wrong after a plan or interval change
type: troubleshooting
audience: customer
status: current
version: 2
effective_date: 2026-11-20
owner: Product Support
use_cases: [3, 9]
related: [HC-005, HC-011, POL-009, TS-002]
---

# Invoice amounts are wrong after a plan or interval change

## 1. First, check whether the amount is actually wrong

Many "wrong" invoices are correct proration:
- An interval change invoices immediately and includes a credit for unused time (HC-005 section 5).
- A mid-cycle upgrade with `create_prorations` adds proration lines to the next invoice (HC-005 section 3).
Compare the invoice's lines with the worked example in HC-005 before treating it as an error.

## 2. Missing lines your integration adds

If your integration adds lines (tax, fees, discounts) when it receives `invoice.created`, and that webhook did not arrive, the invoice finalized after the 1-hour draft window without those lines (HC-011 section 2). Find the cause first (TS-001, TS-002), or the next invoices will be wrong too.

## 3. Correct the invoices

After the cause is fixed:
- `open` invoices: void and reissue.
- `paid` invoices: issue a credit note, or a new invoice for an amount that was under-billed.
See POL-009. Use `GET /v1/invoices?subscription=...&created[gte]=...` to list the affected invoices (API-003).

## 4. If Ledgerly Support is correcting them for you

Support needs written authorization from your Owner or a Billing Admin. Corrections of more than 10 invoices go through an extra review (POL-009 section 4), which usually adds one business day.
