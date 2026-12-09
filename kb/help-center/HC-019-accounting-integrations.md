---
id: HC-019
title: Accounting integrations (QuickBooks Online, Xero, NetSuite)
type: how-to
audience: customer
status: current
version: 1
effective_date: 2026-12-09
owner: Product Support
use_cases: []
related: [HC-001, HC-004, HC-014]
---

# Accounting integrations (QuickBooks Online, Xero, NetSuite)

## 1. Which integrations are available on which plan

| Integration | Starter | Growth | Enterprise |
|---|---|---|---|
| QuickBooks Online | Yes | Yes | Yes |
| Xero | Yes | Yes | Yes |
| NetSuite | No | Yes | Yes |

Only the Owner can connect or disconnect an accounting integration.

## 2. What the NetSuite integration syncs

The NetSuite integration syncs end customers, invoices, credit notes, payments and refunds from Ledgerly to NetSuite. The sync is one way: changes made in NetSuite are not sent back to Ledgerly. New records sync every 15 minutes. One Ledgerly account maps to one NetSuite subsidiary.

## 3. Connect NetSuite

1. In NetSuite, enable **Token-Based Authentication** and create an integration role with the permissions listed on the connection screen.
2. In Ledgerly, go to **Settings → Integrations → NetSuite** and click **Connect**.
3. Map each Ledgerly product to a NetSuite item, and choose the NetSuite accounts for revenue, fees and the bank.
4. Choose how much history to backfill: none, or up to 24 months.

## 4. Moving from QuickBooks Online to NetSuite

Disconnect QuickBooks Online in **Settings → Integrations** before connecting NetSuite. Only one accounting integration can be connected at a time, which prevents the same invoice from being posted to two ledgers. Disconnecting does not delete anything already synced to QuickBooks. Set the NetSuite backfill to start the day after the last QuickBooks sync, shown on the disconnected integration's page.

## 5. Sync errors

Records that fail to sync (for example, an unmapped product) appear in **Settings → Integrations → NetSuite → Sync errors** with the reason. Fix the mapping and click **Retry**; Ledgerly never posts the same record twice.
