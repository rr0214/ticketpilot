---
id: API-005
title: Webhooks: delivery, signing, retries and replay
type: api-reference
audience: customer
status: current
version: 4
effective_date: 2026-06-01
owner: Developer Experience
use_cases: [9]
related: [API-006, TS-001, TS-002, KI-001]
---

# Webhooks: delivery, signing, retries and replay

## 1. Endpoints

Create webhook endpoints in **Developers → Webhooks** or with `POST /v1/webhook_endpoints`. Each endpoint subscribes to a list of event types (or `*` for all) and is pinned to an API version (API-001 section 3).

## 2. Signatures

Every delivery has a `Ledgerly-Signature` header with a timestamp and an HMAC-SHA256 signature. Reject events whose timestamp is more than **5 minutes** old. Rolling the signing secret keeps the old secret valid for 24 hours.

## 3. Retries

Your endpoint must return a 2xx within **10 seconds**. Otherwise Ledgerly retries with exponential backoff for up to **3 days**.

## 4. Automatic disabling

If every delivery to an endpoint fails for **3 consecutive days**, Ledgerly **disables** the endpoint and emails the account's Developers and Owner. A disabled endpoint receives nothing until it is re-enabled. Re-enabling does not resend missed events.

## 5. Replaying missed events

Events are kept for **30 days**. To resend:
- Dashboard: **Developers → Events**, filter, then **Resend**.
- API: `POST /v1/events/{id}/redeliver`.
Events older than 30 days cannot be replayed; rebuild state with the list endpoints (API-003).

## 6. Ordering and duplicates

Delivery order is not guaranteed and the same event can arrive more than once. Use the event `id` to deduplicate.
