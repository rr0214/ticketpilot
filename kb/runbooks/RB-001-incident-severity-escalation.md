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

## 4. One merchant, every call failing

A single ticket can still be a SEV1 candidate. **Page** if one merchant reports that **every** call to a core endpoint (for example `POST /v1/invoices`) has returned 5xx for **10 minutes or more**, with request IDs. Often that merchant is simply the first to notice an outage. The on-call engineer downgrades to SEV2 if the error dashboard is normal for everyone else.

Do not page for one failed request, or for intermittent 5xx that succeed on retry. Those are SEV3 (RB-004).

## 5. Business impact raises urgency, not severity

"Our month-end billing run is blocked" or "payroll is tomorrow" makes the reply urgent, but severity still comes from the definitions in section 1. Include the impact in the page so the incident commander can prioritize.
