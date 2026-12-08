---
id: POL-011
title: Tax errors on Ledgerly invoices (VAT and reverse charge)
type: policy
audience: internal
status: current
version: 1
effective_date: 2026-12-08
owner: Billing Operations
use_cases: []
related: [POL-001, POL-009, POL-010, HC-014]
---

# Tax errors on Ledgerly invoices (VAT and reverse charge)

## 1. Scope

This policy covers VAT and sales tax on the fees a **merchant pays Ledgerly**. It does not cover tax on invoices a merchant sends to its own end customers; merchants configure that themselves.

Ledgerly bills all EU merchants from **Ledgerly Europe Ltd, Ireland** (Irish VAT registration). Prices exclude tax (HC-014 section 3).

## 2. When VAT is charged

| Merchant | VAT on Ledgerly's fees |
|---|---|
| Business in Ireland | Irish VAT at the standard rate |
| Business in another EU country with a **verified** EU VAT ID on file before the invoice was finalized | No VAT: **reverse charge** applies, and the invoice says so |
| Business in another EU country without a verified VAT ID at that time | VAT of the merchant's country |
| Outside the EU | No EU VAT; local sales tax where required |

## 3. When it is a Ledgerly billing error

VAT on an invoice is a **Ledgerly billing error** when the account had a verified EU VAT ID outside Ireland on file **before** the invoice's finalization date, and the invoice still charged VAT.

It is **not** an error when the VAT ID was added, or verified, after the invoice was finalized. Tax applies to that invoice; later invoices use reverse charge. Explain this instead of refunding.

## 4. Remedy

For a billing error under section 3:
- **Paid invoice:** refund **only the tax amount**, in the invoice currency, to the original payment method. Never refund the whole charge, and never convert the amount. Billing Operations also issues a credit note for the tax line (POL-009 section 2).
- **Open invoice:** void and reissue without VAT (POL-009 section 2). No refund is needed.
- Tax errors are billing errors, so the 180-day refund window applies (POL-001 section 3).

## 5. Approval

A tax refund is proposed by TicketPilot and approved by a person, at the refund levels in POL-010.

## 6. Do not

- Do not give tax advice or say whether the merchant can reclaim VAT from their own tax authority.
- Do not promise a refund before the VAT ID check in section 3 is done.
