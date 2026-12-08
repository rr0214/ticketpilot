---
id: TS-002
title: Invoice webhooks failing after switching your Ledgerly plan to annual
type: troubleshooting
audience: customer
status: current
version: 3
effective_date: 2026-11-20
owner: Developer Experience
use_cases: [9]
related: [KI-001, API-001, API-005, API-006, TS-001, TS-003]
---

# Invoice webhooks failing after switching your Ledgerly plan to annual

## 1. Symptoms

- You recently switched your Ledgerly plan from monthly to annual.
- Since then, your system has stopped updating invoices from Ledgerly webhooks, and invoices in your system no longer match Ledgerly.
- You did not change your code.
- In **Developers → Webhooks**, the endpoint shows **Failing**, and delivery attempts show HTTP 400 from your server.

## 2. Cause

Switching your plan to annual moved your account to the latest API version, 2026-11-01. In that version, the invoice total in webhook payloads is `amount_due` instead of `amount`. Handlers that expect `amount` reject the event. This is a known issue we are fixing.

## 3. Confirm it

Open a failed delivery attempt. The payload shows `"api_version": "2026-11-01"` and contains `amount_due` but not `amount`. Earlier successful attempts show your previous API version and `amount`.

## 4. Fix it

1. Update your webhook handler to read `amount_due`. (Reading `amount_due` first and falling back to `amount` works on both versions.)
2. Deploy and send a test event from **Developers → Webhooks → Send test event**.

Rolling back the API version is only possible within 72 hours of the change (API-001 section 5).

## 5. Recover the missed updates

Replay the failed events from **Developers → Events**, filtered by status `failed`. Replays use your current API version, so fix the handler first.

Events can be replayed for **30 days** after they were created. Replay soon; the oldest failed events expire first. After that, re-sync those invoices with `GET /v1/invoices` (API-003).

## 6. Are my Ledgerly invoices wrong?

No. The invoices in Ledgerly, and what your customers were charged, are correct. Only your system's copy is out of date until the events are replayed.
