---
id: API-001
title: Authentication, API keys and API versions
type: api-reference
audience: customer
status: current
version: 4
effective_date: 2026-11-01
owner: Developer Experience
use_cases: [9, 10]
related: [API-002, API-005, KI-001]
---

# Authentication, API keys and API versions

## 1. Base URL and keys

All requests go to `https://api.ledgerly.example/v1`. Authenticate with a secret key in the header `Authorization: Bearer sk_live_...` (or `sk_test_...` in test mode). Only Owners and Developers can create keys (HC-001).

## 2. Key scopes

Restricted keys can be limited to scopes such as `invoices:read`, `invoices:write`, `subscriptions:write` and `webhooks:manage`. A request outside the key's scopes returns `403 insufficient_scope`.

## 3. API versions

Ledgerly releases dated API versions. Each account has one **account API version**, shown in **Developers → API version**. It controls the shape of API responses and of **webhook payloads**. You can override it for a single API request with the header `Ledgerly-Version: 2026-06-01`, but webhook payloads always use the account API version.

## 4. Current versions

| Version | Status | Breaking changes from the previous version |
|---|---|---|
| 2026-11-01 | Latest | In invoice objects and `invoice.*` webhook payloads, `amount` is renamed to `amount_due`. `amount_paid` is added. |
| 2026-06-01 | Supported | `billing_reason` added to invoices. |
| 2025-06-01 | Supported until 2027-06-01 | none listed |

## 5. Upgrading and rolling back

Upgrade from **Developers → API version → Upgrade**. Test your webhook handler against the new payloads first (send a test event from **Developers → Webhooks → Send test event**).

You can **roll back** to the previous version within **72 hours** of an upgrade. After 72 hours a rollback is not possible, and your integration must be updated to the new version.

Some account changes upgrade the account API version automatically. See KI-001.
