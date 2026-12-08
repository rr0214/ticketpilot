---
id: API-001
title: Authentication, API keys and API versions
type: api-reference
audience: customer
status: current
version: 3
effective_date: 2026-06-01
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

Ledgerly releases dated API versions (for example `2025-06-01`). Each account has a **default version** set when it was created. You can override it per request with the header `Ledgerly-Version: 2025-06-01`.

**Webhook endpoints have their own pinned version.** An endpoint keeps the API version it was created with, even after the account's default is upgraded. Check it in **Developers → Webhooks → (endpoint) → API version**. Upgrading the account default does not upgrade existing endpoints.

## 4. Current versions

| Version | Status |
|---|---|
| 2026-09-01 | Latest |
| 2025-06-01 | Supported |
| 2024-03-15 | Supported until 2027-03-15. Affected by KI-001. |
| 2023-08-01 | Deprecated. Affected by KI-001. |
