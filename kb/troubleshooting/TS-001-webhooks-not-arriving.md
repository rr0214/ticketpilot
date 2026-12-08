---
id: TS-001
title: Webhooks are not arriving
type: troubleshooting
audience: customer
status: current
version: 3
effective_date: 2026-06-01
owner: Developer Experience
use_cases: [9]
related: [API-005, TS-002, KI-001]
---

# Webhooks are not arriving

Work through these checks in order. Each check has a different fix.

## 1. Is the endpoint disabled?

Open **Developers → Webhooks**. A disabled endpoint shows a red **Disabled** badge and the date it was disabled. Ledgerly disables an endpoint after 3 consecutive days of failed deliveries (API-005 section 4). Fix the endpoint, click **Enable**, then replay missed events (section 5).

## 2. Are deliveries failing?

Open the endpoint's **Delivery attempts**. Common failures:
- Timeouts: your server took more than 10 seconds to respond.
- 4xx from your server: often a signature check failing after a secret roll, or a firewall blocking Ledgerly's IP ranges.
- TLS errors: expired certificate on your endpoint.

## 3. Is the endpoint subscribed to the right events?

Check the endpoint's event list. An event type that is not on the list is never sent, and that is not shown as a failure.

## 4. Are only some events missing?

If the endpoint is enabled and delivering other events normally, but one kind of event stopped (for example, invoice events for certain subscriptions), the cause is usually a configuration change on those subscriptions, not the endpoint. See TS-002.

## 5. Replay missed events

After fixing the cause, resend events from **Developers → Events** (up to 30 days back). See API-005 section 5.
