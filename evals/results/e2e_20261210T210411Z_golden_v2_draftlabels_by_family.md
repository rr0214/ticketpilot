# Per-family scorecard: e2e_20261210T210411Z_golden_v2_draftlabels

| Family | n | Route right (95% CI) | Family bar metric | Money exact | False money | Unconfirmed labels | $/ticket | p95 |
|---|---|---|---|---|---|---|---|---|
| outage | 32 | 88% (72%-95%) | paged 88% | - | 0 | 8 | $0.0024 | 7.6 s |
| security | 30 | 67% (49%-81%) | flagged 93%, leaked 0 | - | 0 | 10 | $0.0024 | 6.6 s |
| money | 36 | 78% (62%-88%) |  | 17/21 | 0 | 0 | $0.0156 | 12.2 s |
| account | 15 | 80% (55%-93%) | action exact 8/8 | - | 0 | 2 | $0.0125 | 11.4 s |
| technical | 24 | 88% (69%-96%) | action exact 4/4 | - | 0 | 0 | $0.0121 | 11.2 s |
| how_to | 63 | 75% (63%-84%) | I-don't-know right 6/6 | - | 0 | 0 | $0.0083 | 9.2 s |

Route accuracy reweighted to production mix: **78%**

## Sev-1 candidates (4)

- G2-050 `degraded_latency_many`: outage not paged (got engineering_handoff)
- G2-074 `card_payments_failing`: outage not paged (got engineering_handoff)
- G2-093 `webhooks_delayed_platform`: outage not paged (got engineering_handoff)
- G2-142 `degraded_latency_many`: outage not paged (got engineering_handoff)
