---
id: HC-015
title: Customer tax IDs and reverse charge on your invoices
type: how-to
audience: customer
status: current
version: 1
effective_date: 2026-12-09
owner: Product Support
use_cases: []
related: [HC-001, HC-011, HC-014]
---

# Customer tax IDs and reverse charge on your invoices

## 1. Which invoices this covers

This article covers the invoices a merchant sends to its own end customers through Ledgerly. It is not about the invoice Ledgerly sends the merchant for its Ledgerly plan. Questions about VAT on a Ledgerly plan invoice go to Ledgerly support.

## 2. Add an end customer's tax ID

Owners and Billing Admins can add a tax ID to an end customer:

1. Go to **Customers** and open the customer.
2. Under **Tax IDs**, click **Add tax ID**.
3. Choose the type (for example **EU VAT**, **UK VAT** or **Australian ABN**) and enter the number with its country prefix, for example `DE123456789`.

Through the API, a tax ID is set in the `tax_ids` array on the customer object. A customer can have up to 5 tax IDs.

## 3. How Ledgerly verifies EU VAT IDs

Ledgerly checks every EU VAT ID against the EU's VIES service when it is added. The tax ID shows one of three statuses: `pending` (the check is running, usually under a minute), `verified`, or `unverified` (VIES rejected the number or was unavailable for 24 hours). Only a `verified` EU VAT ID turns on reverse charge.

## 4. When reverse charge appears on an invoice

Reverse charge applies automatically when all four conditions hold at the moment the invoice is finalized:

- **Ledgerly Tax** is turned on in **Settings → Tax**.
- The merchant's tax registration (in **Settings → Tax → Registrations**) is in an EU country.
- The end customer's billing address is in a different EU country.
- The end customer has a `verified` EU VAT ID.

The invoice then charges 0% VAT, prints the customer's VAT ID under the billing address, and adds the line "Reverse charge: VAT to be accounted for by the recipient". If any condition is missing, Ledgerly charges the VAT rate of the customer's country.

## 5. Invoices that were already finalized

Adding or verifying a tax ID changes only invoices finalized afterwards. A finalized invoice is never recalculated. To correct VAT on an earlier invoice, issue a credit note for the VAT amount and, if needed, a new invoice (see HC-011 section 5).
