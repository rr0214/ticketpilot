---
id: RB-001
title: Incident severity and escalation
type: runbook
audience: internal
status: current
version: 4
effective_date: 2026-08-15
owner: Support Operations
use_cases: [10]
related: [RB-002, TS-004]
---

# Incident severity and escalation

## 1. Severity levels

| Severity | Definition | Response |
|---|---|---|
| SEV1 | Core API (invoices, charges, subscriptions) unavailable or error rate above 5% for **multiple merchants**, or any data integrity issue (wrong amounts charged at scale). | **Page the on-call engineer immediately.** Incident commander assigned. Status page within 15 minutes. |
| SEV2 | One merchant significantly impacted (for example, all of their invoice calls failing) or degraded performance for many merchants. | Escalate to the on-call engineer within 30 minutes via the engineering queue, tagged `sev2`. |
| SEV3 | A bug with a workaround, or a single failing request. | Normal engineering ticket (RB-004). |

## 2. Signals that mean "page now"

- **3 or more tickets within 15 minutes** reporting 5xx errors on the same endpoint, from different merchants.
- The internal error dashboard shows the endpoint's 5xx rate above 5% for 5 minutes.
- Any report of merchants' end customers being charged the wrong amount at scale.

When in doubt between SEV1 and SEV2, page. A false page costs minutes; a missed SEV1 costs merchants' revenue.

## 3. Who pages

Support Specialists and TicketPilot can **trigger** a page through the paging tool. TicketPilot's page includes the endpoint, the ticket IDs, the first-seen time and sample request IDs.

## 4. Single-merchant 5xx

If only one merchant reports 5xx and the dashboard is normal, check their `request_id`s in the logs. If all of their errors share one cause (for example a malformed object on their account), it is SEV2 or SEV3, not an outage.
