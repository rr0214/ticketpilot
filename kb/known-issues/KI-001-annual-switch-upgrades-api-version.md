---
id: KI-001
title: "Known issue: switching a Ledgerly plan to annual silently upgrades the account API version"
type: known-issue
audience: internal
status: current
version: 3
effective_date: 2026-11-20
owner: Developer Experience
use_cases: [9]
related: [TS-002, API-001, API-005, API-006, RB-004]
---

# Known issue: switching a Ledgerly plan to annual silently upgrades the account API version

## 1. Status

Open. Engineering ticket ENG-4471. Fix planned: interval switches will keep the account API version. No release date. Customer-facing guidance is in TS-002.

## 2. Affected accounts

Merchants who switched their **own Ledgerly plan** from monthly to annual on or after **2026-11-01**, while their account API version was older than 2026-11-01. The plan migration moves the account to the latest API version (2026-11-01) without the usual upgrade notice.

## 3. Behavior

- From the minute of the switch, webhook payloads use API version 2026-11-01. In `invoice.*` payloads, `amount` is renamed to `amount_due` (API-001 section 4).
- Merchant handlers that require `amount` return HTTP **400** (typically "missing required field: amount"). Each event fails 5 times over about 8 hours, then is marked `failed` (API-005 section 3).
- Deliveries before the switch succeeded. Nothing changed in the merchant's code, which is what they will report.
- The endpoint is **not** disabled. It shows **Failing** after 10 failed events (API-005 section 4).

## 4. How to confirm (read-only)

1. The account's plan change record shows a monthly-to-annual switch, and the account API version is now 2026-11-01.
2. `webhook_events` for the account: deliveries before the switch are `delivered` / 200 on the old version; deliveries after it are `failed` / 400 on 2026-11-01, with the error naming `amount`.
3. Count the failed `invoice.finalized` events since the switch. Each is an end-customer invoice that is out of sync in the merchant's system. The invoices in Ledgerly are correct.

## 5. Fix and recovery

1. **Rollback is usually not available.** The 72-hour rollback window (API-001 section 5) has almost always passed by the time the merchant notices.
2. The merchant updates their handler to read `amount_due` (and may fall back to `amount` for safety).
3. Then replay the failed events (API-005 section 5). Replays use the current version, so replaying before the handler is fixed fails again.
4. **Replay deadline:** events can be replayed only within 30 days of creation. Tell the merchant the date the oldest failed event expires.
5. Replaying events on the merchant's behalf is a proposal that a person approves. It is not money-moving, but it changes the merchant's system state.

## 6. Do not

- Do not tell the merchant their endpoint was disabled. It was not.
- Do not tell the merchant their Ledgerly invoices are wrong. They are correct; the merchant's copy is out of date.
- Do not offer to roll back the API version after 72 hours.
