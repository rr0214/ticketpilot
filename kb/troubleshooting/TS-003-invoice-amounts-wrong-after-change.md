---
id: TS-003
title: Invoice amounts look wrong after a plan or interval change
type: troubleshooting
audience: customer
status: current
version: 3
effective_date: 2026-11-20
owner: Product Support
use_cases: [3, 9]
related: [HC-005, HC-011, POL-009, TS-002]
---

# Invoice amounts look wrong after a plan or interval change

## 1. First, check whether the amount is actually wrong

Many "wrong" invoices are correct proration:
- An interval change invoices immediately and includes a credit for unused time (HC-005 section 5).
- A mid-cycle upgrade with `create_prorations` adds proration lines to the next invoice (HC-005 section 3).
Compare the invoice's lines with the worked example in HC-005 before treating it as an error.

## 2. Wrong in your system, right in Ledgerly

If invoices in Ledgerly look right but invoices in **your** system are wrong or stale, your system missed webhook updates. Check TS-001, and TS-002 if you recently switched your Ledgerly plan to annual. Replaying the failed events fixes your copy; nothing needs to change in Ledgerly.

## 3. Wrong in Ledgerly

If the invoice in Ledgerly itself is wrong (for example, a line your integration adds during the 1-hour draft window is missing, HC-011 section 2), fix the cause first, then correct the invoices:
- `open` invoices: void and reissue.
- `paid` invoices: issue a credit note, or a new invoice for an amount that was under-billed.
See POL-009. Use `GET /v1/invoices?subscription=...&created[gte]=...` to list them (API-003).

## 4. If Ledgerly Support is correcting them for you

Support needs written authorization from your Owner or a Billing Admin. Corrections of more than 10 invoices go through an extra review (POL-009 section 4), which usually adds one business day.
