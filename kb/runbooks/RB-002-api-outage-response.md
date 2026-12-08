---
id: RB-002
title: API outage response (support side)
type: runbook
audience: internal
status: current
version: 3
effective_date: 2026-08-15
owner: Support Operations
use_cases: [10]
related: [RB-001, TS-004, POL-003]
---

# API outage response (support side)

## 1. First 15 minutes

1. Confirm severity with RB-001 and page if SEV1.
2. Tag every related ticket with the incident ID so they can be answered together.
3. Do not try workarounds on merchants' accounts during an active incident.

## 2. What to tell merchants

- Acknowledge the problem and link `status.ledgerly.example`.
- Tell them to retry with backoff and the same idempotency key (API-002 section 3).
- **Do not** speculate on the cause.
- **Do not** give an ETA unless the incident commander has published one on the status page.
- **Do not** offer refunds, credits or SLA credits during the incident.

## 3. SLA credits after an incident

Only Enterprise merchants have an SLA (POL-003 section 5). If an Enterprise merchant asks, explain that they can request a service credit within 30 days after the month ends. Starter and Growth merchants are not eligible, but they may receive a goodwill credit at a Team Lead's discretion (POL-003 section 4).

## 4. After resolution

Reply to every tagged ticket with the resolution summary from the status page. Close tickets only after the merchant confirms or after 3 business days without a reply.
