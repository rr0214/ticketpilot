# Ledgerly knowledge base (fictional)

This folder is the corpus the TicketPilot Knowledge agent retrieves from. Ledgerly is a **fictional** billing platform used by about 2,000 mid-market SaaS companies. Every name, number, URL and policy here is invented. Domains use the reserved `.example` TLD.

## Two layers of "customer" (read this first)

Ledgerly support serves **merchants**: the SaaS companies that pay Ledgerly for a plan (Starter, Growth, Enterprise). Merchants use Ledgerly to bill **end customers**. So there are two different billing relationships in this corpus:

| Relationship | Who pays whom | Docs |
|---|---|---|
| Ledgerly account billing | Merchant pays Ledgerly | `policies/` (refunds, credits, retention, cancellation of the Ledgerly plan) |
| Product features | Merchant's end customers pay the merchant, through Ledgerly | `help-center/` features (coupons, proration, exports, interval switches), `api/` |

Mixing the two is a classic retrieval failure. For example, Ledgerly's refund policy (POL-001) does not govern how a merchant refunds its own end customers.

## Document IDs and citation keys

| Prefix | Type | Audience |
|---|---|---|
| `HC-` | Help center how-to | customer |
| `POL-` | Policy | internal (customer-safe summary noted inside) |
| `API-` | API and webhook reference | customer |
| `TS-` | Troubleshooting guide | customer |
| `RB-` | Support and incident runbook | internal |
| `KI-` | Known issue | internal |
| `REF-` | Glossary and reference | customer |

- IDs are **stable**. Never renumber or reuse an ID. Retire a doc by setting `status: superseded` and `superseded_by`.
- Every section heading starts with a section number: `## 3. Refund window`. The citation key for a chunk is `<doc id>§<section>`, for example `POL-001§3`.
- Chunk on `##` headings. Sections are written to stand alone (each repeats the noun it is about rather than saying "it"), so a single chunk can be cited without its neighbours.

## Front matter

Every doc starts with YAML front matter:

```yaml
id: POL-001            # stable ID
title: Refund policy
type: policy            # how-to | policy | api-reference | troubleshooting | runbook | known-issue | reference
audience: internal      # customer | internal
status: current         # current | superseded
version: 3
effective_date: 2026-09-01
owner: Billing Operations
use_cases: [7, 8]       # which of the 10 TicketPilot use cases this grounds
related: [POL-004, POL-010]
```

Retrieval should filter `status: current` by default and pass `audience` through to the Drafting agent, which must never quote an `internal` doc verbatim to a customer (it may state the outcome, not internal thresholds or approver names).

## Precedence when docs seem to disagree

Some docs intentionally look like they conflict, so groundedness evals are meaningful. The resolution rules are:

1. `current` beats `superseded` (POL-002 is the old refund policy and must not be cited for decisions).
2. A specific policy beats a general one (POL-004 duplicate charges overrides the general refund window in POL-001).
3. An internal policy beats a customer-facing summary of it (HC articles simplify; POL docs decide).
4. A known issue (KI) beats a how-to for the affected configuration.
5. If two current docs still conflict, the agent says it is unsure and escalates. It does not pick one.

See `COVERAGE.md` for the use-case grounding map, the deliberate traps, and questions the KB intentionally cannot answer.
