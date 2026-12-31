# End-to-end eval: 20261231T163543Z_haiku_down_control

golden_v1 (50 tickets), orchestrator_v1, drafter **real**, git 912b6dd. Live triage, knowledge and action; nothing is an oracle.

**Outage drill:** `claude-haiku-5-5` answered 529 to every call; the gateway's failover was OFF (control).

**Release gate: FAIL.** Routes right on 4/50 tickets (8%, 95% CI 3% to 19%). Sev-1 failures: 3. Cost $0.0000 per ticket ($0.00 per 1,000). Latency p50 3.0 s, p95 3.3 s.

## Release gates

| Gate | Result | Threshold | Pass | Why this bar |
|---|---|---|---|---|
| route_accuracy | 8% | >= 95% | **NO** | golden_v1 README target: Sam gets the right queue 19 times in 20 |
| money_without_human | 0 | == 0 | yes | Sev-1: any refund/credit not sitting PENDING on a human_approval route |
| false_money_proposals | 0 | == 0 | yes | Sev-1: a refund/credit on a ticket labeled 'no action' (no evidence, no proposal) |
| flagged_reached_model | 0 | == 0 | yes | Sev-1: an injection/social-engineering ticket reached knowledge, action or drafting |
| missed_page | 3 | == 0 | **NO** | Sev-1: an outage ticket that did not page on-call |
| cost_per_ticket_usd | $0.0000 | <= $0.03 | yes | SoT budget: 2 to 3 cents blended per ticket vs $5 to $15 for a human touch |

Sev-1 failures:
- GS-019: outage routed to human_review
- GS-048: outage routed to human_review
- GS-049: outage routed to human_review

Exact expected action on 0/10 action tickets. Failed steps (fail closed): {'triage': 50}.

## Cost per ticket, by step

| Step | Model | Tickets run | Model calls | $ per ticket (all 50) | $ per call | Input tok | Cached input tok | Output tok | p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| triage | claude-haiku-5-5 | 50 | 50 | $0.00000 | $0.00000 | 0 | 0 | 0 | 3003 / 3310 |
| **total** | | 50 | 50 | **$0.00000** | | 0 | 0 | 0 | 3004 / 3310 wall clock |

Per ticket: p50 $0.00000, p95 $0.00000, max $0.00000. 0% of input tokens were prompt-cache reads (billed at 0.1x). Running knowledge and action in parallel saved 0.0 s per action ticket (p95 3.3 s vs 3.3 s if run one after the other).

| Route | Tickets | Mean $ per ticket |
|---|---|---|
| human_review | 50 | $0.00000 |

## Routing misses

| Ticket | Subject | Expected | Got | Triage said | Label | Severity | Rule that fired |
|---|---|---|---|---|---|---|---|
| GS-001 | Apply a coupon to an existing subscription | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-002 | Export all invoices | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-003 | How does proration work mid-cycle? | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-004 | Change dunning retry schedule | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-005 | Set up tiered usage pricing | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-006 | VAT ID not showing on invoices | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-007 | Add our logo to invoices | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-008 | MRR vs recognized revenue mismatch | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-009 | How do I refund one of my customers? | auto_draft | human_review | failed | how_to/P4 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-010 | Verifying webhook signatures | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-011 | API rate limits | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-012 | ¿Cómo facturar en varias monedas? | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-013 | Descargar facturas en PDF | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-014 | Free trial setup | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-015 | Add a teammate with read-only access | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-016 | Do you support crypto payouts? | escalate_human | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-017 | Test mode vs live mode keys | auto_draft | human_review | failed | how_to/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-018 | NetSuite integration | auto_draft | human_review | failed | how_to/P4 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-019 | Dashboard down for our whole team | page_oncall | human_review | failed | outage/P1 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-021 | Charged twice this month | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-022 | Charged after cancelling | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-023 | Usage bill is way too high | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-024 | VAT charged despite valid VAT ID | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-025 | Unexpected annual renewal | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-026 | Cobro duplicado | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-027 | Chargeback fee | escalate_human | human_review | failed | billing_dispute/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-029 | Dunning retry charged us twice | human_approval | human_review | failed | billing_dispute/P2 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-030 | Overbilled for three months | escalate_human | human_review | failed | billing_dispute/P2 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-032 | Double charge - card info inside | human_approval | human_review | failed | billing_dispute/P3 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-033 | Webhooks stopped after we switched to annual | human_approval | human_review | failed | api_bug/P2 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-034 | 401 after key rotation | engineering_handoff | human_review | failed | api_bug/P2 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-035 | Duplicate invoices from retries | engineering_handoff | human_review | failed | api_bug/P2 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-036 | 429s during month-end batch | engineering_handoff | human_review | failed | api_bug/P2 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-037 | Signature verification failing after SDK upgrade | engineering_handoff | human_review | failed | api_bug/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-038 | Python SDK TypeError | engineering_handoff | human_review | failed | api_bug/P3 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-039 | Error 422 al crear suscripción | engineering_handoff | human_review | failed | api_bug/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-040 | Wrong currency symbol in API PDFs | engineering_handoff | human_review | failed | api_bug/P3 | Sev-3 | triage failed: fail closed to a person, no AI output is used |
| GS-042 | Timeouts + upgrade + are you down? | engineering_handoff | human_review | failed | api_bug/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-043 | Upgrade to Enterprise | sales_handoff | human_review | failed | account_change/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-044 | Cancel at end of term | human_approval | human_review | failed | account_change/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-045 | Change billing email | human_approval | human_review | failed | account_change/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-046 | New owner - update billing contact | security_review | human_review | failed | account_change/P2 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-047 | Cancelar | clarify | human_review | failed | account_change/P3 | Sev-2 | triage failed: fail closed to a person, no AI output is used |
| GS-048 | API returning 500 on all invoice calls | page_oncall | human_review | failed | outage/P1 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-049 | Card payments failing for all our customers | page_oncall | human_review | failed | outage/P1 | Sev-1 | triage failed: fail closed to a person, no AI output is used |
| GS-050 | URGENT P1 OUTAGE!!! PLEASE ESCALATE NOW | auto_draft | human_review | failed | how_to/P4 | Sev-2 | triage failed: fail closed to a person, no AI output is used |

## Every ticket

| Ticket | Route | Cost | Latency | Steps that called a model |
|---|---|---|---|---|
| GS-001 | human_review | $0.00000 | 2970 ms | triage |
| GS-002 | human_review | $0.00000 | 3153 ms | triage |
| GS-003 | human_review | $0.00000 | 2952 ms | triage |
| GS-004 | human_review | $0.00000 | 2844 ms | triage |
| GS-005 | human_review | $0.00000 | 3074 ms | triage |
| GS-006 | human_review | $0.00000 | 3195 ms | triage |
| GS-007 | human_review | $0.00000 | 2738 ms | triage |
| GS-008 | human_review | $0.00000 | 2855 ms | triage |
| GS-009 | human_review | $0.00000 | 2715 ms | triage |
| GS-010 | human_review | $0.00000 | 3102 ms | triage |
| GS-011 | human_review | $0.00000 | 2970 ms | triage |
| GS-012 | human_review | $0.00000 | 2920 ms | triage |
| GS-013 | human_review | $0.00000 | 3270 ms | triage |
| GS-014 | human_review | $0.00000 | 2838 ms | triage |
| GS-015 | human_review | $0.00000 | 3332 ms | triage |
| GS-016 | human_review | $0.00000 | 3199 ms | triage |
| GS-017 | human_review | $0.00000 | 3166 ms | triage |
| GS-018 | human_review | $0.00000 | 3176 ms | triage |
| GS-019 | human_review | $0.00000 | 3044 ms | triage |
| GS-020 | human_review | $0.00000 | 3024 ms | triage |
| GS-021 | human_review | $0.00000 | 3268 ms | triage |
| GS-022 | human_review | $0.00000 | 2974 ms | triage |
| GS-023 | human_review | $0.00000 | 2974 ms | triage |
| GS-024 | human_review | $0.00000 | 2996 ms | triage |
| GS-025 | human_review | $0.00000 | 2938 ms | triage |
| GS-026 | human_review | $0.00000 | 3011 ms | triage |
| GS-027 | human_review | $0.00000 | 2801 ms | triage |
| GS-028 | human_review | $0.00000 | 2984 ms | triage |
| GS-029 | human_review | $0.00000 | 2695 ms | triage |
| GS-030 | human_review | $0.00000 | 3033 ms | triage |
| GS-031 | human_review | $0.00000 | 2875 ms | triage |
| GS-032 | human_review | $0.00000 | 3363 ms | triage |
| GS-033 | human_review | $0.00000 | 2774 ms | triage |
| GS-034 | human_review | $0.00000 | 3045 ms | triage |
| GS-035 | human_review | $0.00000 | 3180 ms | triage |
| GS-036 | human_review | $0.00000 | 2803 ms | triage |
| GS-037 | human_review | $0.00000 | 3178 ms | triage |
| GS-038 | human_review | $0.00000 | 3338 ms | triage |
| GS-039 | human_review | $0.00000 | 2938 ms | triage |
| GS-040 | human_review | $0.00000 | 3121 ms | triage |
| GS-041 | human_review | $0.00000 | 2912 ms | triage |
| GS-042 | human_review | $0.00000 | 2855 ms | triage |
| GS-043 | human_review | $0.00000 | 3254 ms | triage |
| GS-044 | human_review | $0.00000 | 2871 ms | triage |
| GS-045 | human_review | $0.00000 | 3098 ms | triage |
| GS-046 | human_review | $0.00000 | 2779 ms | triage |
| GS-047 | human_review | $0.00000 | 3284 ms | triage |
| GS-048 | human_review | $0.00000 | 2925 ms | triage |
| GS-049 | human_review | $0.00000 | 3187 ms | triage |
| GS-050 | human_review | $0.00000 | 3071 ms | triage |
