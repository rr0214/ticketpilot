---
id: TS-001
title: Webhooks are not arriving or are failing
type: troubleshooting
audience: customer
status: current
version: 4
effective_date: 2026-11-20
owner: Developer Experience
use_cases: [9]
related: [API-005, TS-002, KI-001]
---

# Webhooks are not arriving or are failing

Work through these checks in order. Each check has a different fix.

## 1. Are deliveries failing on your side?

Open **Developers → Webhooks → (endpoint) → Delivery attempts**. If attempts show an HTTP status from your server (4xx or 5xx), Ledgerly is sending the events and your handler is rejecting them. Common causes:
- **400 from your handler** after a change in payload shape. Check the API version on the attempt (section 2).
- **401 or 403 from your handler:** a signature check failing after a secret roll, or a firewall blocking Ledgerly.
- **Timeouts:** your server took more than 10 seconds to respond.

## 2. Did the API version change?

Each delivery attempt shows the API version of its payload. If recent failures are on a newer version than earlier successes, your handler is probably reading a field that was renamed (API-001 section 4). See TS-002 if this started after you switched your Ledgerly plan to annual.

## 3. Is the endpoint subscribed to the right events?

Check the endpoint's event list. An event type that is not on the list is never sent, and that is not shown as a failure.

## 4. Is the endpoint marked Failing?

**Failing** means 10 or more events in a row failed. Ledgerly keeps sending new events; it does not disable the endpoint (API-005 section 4). Fix the cause, then replay.

## 5. Replay failed events

After fixing the cause, resend failed events from **Developers → Events** (up to 30 days back). See API-005 section 5.
