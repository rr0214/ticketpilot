---
id: POL-003
title: Account credits policy
type: policy
audience: internal
status: current
version: 2
effective_date: 2026-09-01
owner: Billing Operations
use_cases: [8, 4]
related: [POL-001, POL-005, POL-010]
---

# Account credits policy

## 1. What a credit is

An account credit is a balance that Ledgerly applies automatically to a merchant's next Ledgerly invoices until it is used up. Credits are shown in **Settings → Billing → Credit balance**.

## 2. Expiry

- Credits expire **12 months** after they are issued.
- **Exception:** credits issued to fix a Ledgerly billing error (wrong charge, charge after cancellation that should not have happened) never expire.

## 3. Credits are not cash

Credits cannot be transferred to another account or withdrawn as cash.

**Exception on account closure:** when an account is fully closed, unused credits that were issued for a Ledgerly billing error are refunded to the original payment method. Goodwill, retention and SLA credits are forfeited.

## 4. Goodwill credits

Agents may propose goodwill credits for service problems. Goodwill credits are capped at **one month of the merchant's plan fee** per incident.

## 5. SLA service credits (Enterprise only)

Only Enterprise contracts include an uptime SLA (99.95% monthly for the core API). If uptime falls below the SLA, the merchant may claim a service credit of 10% of the monthly fee per 0.1% below the SLA, capped at 30% of that month's fee. The **merchant must request** the credit within **30 days** after the month ends. Starter and Growth plans have no SLA and no SLA credits. Agents must not offer SLA credits proactively.

## 6. Approvals

Credits need a human approver. See POL-010.
