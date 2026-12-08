---
id: HC-006
title: Upgrade or downgrade your Ledgerly plan
type: how-to
audience: customer
status: current
version: 4
effective_date: 2026-09-01
owner: Product Support
use_cases: [4, 9]
related: [HC-014, HC-001, POL-008, POL-010, TS-002]
---

# Upgrade or downgrade your Ledgerly plan

This article is about the plan **your company** pays Ledgerly for. To change an end customer's subscription, see HC-005 and API-004.

## 1. Who can change the plan

Owners and Billing Admins can switch between Starter and Growth. Only the **Owner** can sign an Enterprise order form (HC-001).

## 2. Starter to Growth (self-serve)

Go to **Settings → Plan → Change plan** and choose Growth. The upgrade takes effect immediately. Ledgerly charges the prorated difference for the rest of the current period on the same day.

## 3. Growth to Enterprise (sales-assisted)

Enterprise is **not** available as a self-serve switch. To upgrade from Growth to Enterprise:

1. Click **Settings → Plan → Talk to sales**, or ask Support to start the request.
2. An Account Executive confirms the Enterprise terms. Enterprise requires a minimum annual commitment of **$20,000**, billed annually.
3. The Owner signs the order form.
4. The Enterprise plan starts on the order form's start date.

Support can start the request but cannot switch an account to Enterprise without a signed order form.

## 4. What happens to the Growth charges you already paid

- **Growth monthly to Enterprise:** the unused part of the current Growth month is credited to the first Enterprise invoice.
- **Growth annual to Enterprise:** the unused months of the Growth annual term are credited to the first Enterprise invoice. Credits are not refunded to the card.

## 5. Switching your plan between monthly and annual

Owners and Billing Admins can switch Starter or Growth from monthly to annual in **Settings → Plan → Billing interval**. The annual fee is charged immediately, less a credit for unused days of the current month. If your integration uses webhooks, read TS-002 first: the switch currently moves your account to the latest API version.

Switching from annual back to monthly takes effect at the end of the annual term.

## 6. Downgrades

Downgrades (Enterprise to Growth, or Growth to Starter) take effect at the **end of the current billing term**. No prorated refund is issued for the rest of the term. Enterprise downgrades are subject to the order form; an Enterprise account cannot downgrade before its committed term ends.

## 7. Features that change on Enterprise

Enterprise adds SSO, a 99.95% API uptime SLA with service credits (POL-003 section 5), a dedicated Customer Success Manager, and higher API rate limits (API-002 section 4).
