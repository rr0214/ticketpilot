---
id: API-005
title: Webhooks: delivery, signing, retries and replay
type: api-reference
audience: customer
status: current
version: 5
effective_date: 2026-11-01
owner: Developer Experience
use_cases: [9]
related: [API-006, TS-001, TS-002, KI-001]
---

# Webhooks: delivery, signing, retries and replay

## 1. Endpoints

Create webhook endpoints in **Developers → Webhooks** or with `POST /v1/webhook_endpoints`. Each endpoint subscribes to a list of event types (or `*` for all). Payloads use the account API version (API-001 section 3).

## 2. Signatures

Every delivery has a `Ledgerly-Signature` header with a timestamp and an HMAC-SHA256 signature. Reject events whose timestamp is more than **5 minutes** old. Rolling the signing secret keeps the old secret valid for 24 hours.

## 3. Retries

Your endpoint must return a 2xx within **10 seconds**. A non-2xx response or a timeout counts as a failure. Ledgerly makes up to **5 attempts** per event over about **8 hours** (after roughly 5 minutes, 30 minutes, 2 hours and 8 hours). After the fifth failure the event's delivery status becomes `failed` and Ledgerly stops retrying that event.

## 4. Failing endpoints are not disabled

Ledgerly does **not** disable endpoints automatically. After **10 consecutive failed events**, Ledgerly emails the account's Developers and Owner and marks the endpoint **Failing** in the Dashboard. New events keep being sent and keep failing until the cause is fixed.

## 5. Replaying failed events

Events are kept for **30 days** from creation. To resend:
- Dashboard: **Developers → Events**, filter by status `failed`, select, then **Resend**.
- API: `POST /v1/events/{id}/redeliver`.

Replayed events use the **current** account API version, not the version they were first sent with. Fix your handler before replaying, or the replays fail the same way.

Events older than 30 days cannot be replayed. Rebuild state with the list endpoints instead (API-003).

## 6. Ordering and duplicates

Delivery order is not guaranteed and the same event can arrive more than once. Use the event `id` to deduplicate.
