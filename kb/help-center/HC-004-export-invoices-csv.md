---
id: HC-004
title: Export invoices to CSV
type: how-to
audience: customer
status: current
version: 5
effective_date: 2026-08-01
owner: Product Support
use_cases: [2]
related: [HC-001, API-003, HC-013]
---

# Export invoices to CSV

## 1. Who can export

Owners, Billing Admins and Finance Viewers can export invoices from the Dashboard. Developers cannot use the Dashboard export but can list invoices through the API (see section 5 and API-003).

## 2. Export from the Dashboard

1. Go to **Billing → Invoices**.
2. Set the **Date range** and any filters (status, customer, currency).
3. Click **Export → CSV**.
4. Ledgerly emails a download link to the user who started the export. The link expires after **24 hours**.

## 3. Limits on a single export

- The date range can be at most **12 months**.
- A single export can contain at most **50,000 rows**.

To export more than 12 months ("all invoices since we started"), run one export per 12-month range, or set up a scheduled export in **Reports** (HC-013 section 3), or page through the API.

## 4. What "all invoices" includes

By default the export includes invoices with status `open`, `paid`, `void` and `uncollectible`. **Draft invoices are excluded by default.** Add `draft` in the Status filter to include them.

## 5. Formats and gotchas

- All timestamps are in **UTC**, not the account's display time zone. Totals near month boundaries can differ from the Dashboard view for this reason.
- Amounts in the CSV are in **major units** (for example, `480.00`) with a `currency` column. Amounts in the API are in **minor units** (for example, `48000`). Reconciliations that mix the two are off by a factor of 100.
- One row per invoice. For one row per line item, choose **Export → CSV (line items)**.
