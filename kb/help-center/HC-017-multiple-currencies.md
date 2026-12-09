---
id: HC-017
title: Bill end customers in more than one currency
type: how-to
audience: customer
status: current
version: 1
effective_date: 2026-12-09
owner: Product Support
use_cases: []
related: [HC-001, HC-004, HC-006, HC-013, HC-014]
---

# Bill end customers in more than one currency

## 1. Which plans support more than one currency

Growth and Enterprise accounts can bill end customers in any of 40 supported currencies from one Ledgerly account, including USD, EUR, GBP, CAD, AUD, MXN and BRL. Starter accounts bill in one currency, the account's default currency. Upgrading from Starter to Growth is self-serve (see HC-006).

## 2. Add prices in another currency

A price has exactly one currency. To sell the same plan in several currencies:

1. Go to **Products**, open the product, and click **Add price**.
2. Choose the currency, for example `MXN`, and enter the amount in that currency.
3. Repeat for each currency, for example a separate `EUR` price.

Ledgerly does not convert prices automatically; each currency's amount is set by the merchant.

## 3. Each end customer has one currency

An end customer's currency is fixed by their first finalized invoice. After that, every subscription and invoice for that customer must use the same currency. To bill the same company in a second currency, create a second customer record.

## 4. Reports with several currencies

Revenue reports (HC-013) show totals per currency, plus a converted total in the default currency using the day's rate on each invoice date. CSV exports (HC-004) keep each invoice in its own currency with a `currency` column.
