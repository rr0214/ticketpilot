# SxS (triage): triage_v3 vs triage_v4

**triage_v4 passed 46/50, triage_v3 passed 44/50.** They disagreed on 6 ticket(s): triage_v4 won 4, triage_v3 won 2. Exact McNemar p = 0.6875: **not distinguishable from noise** at this sample size. With 6 disagreements, triage_v4 would need to win 6 of them to be significant. 

A = `evals/results/triage_20261208T174059Z.jsonl`  
B = `evals/results/triage_20261209T173242Z.jsonl`

| | triage_v3 (A) | triage_v4 (B) |
|---|---|---|
| Passed | 44/50 | 46/50 |
| Won (passed where the other failed) | 2 | 4 |
| Cost per ticket | $0.00014 | $0.00015 (1.05x) |
| Cost per 1,000 tickets | $0.14 | $0.15 |
| Latency p50 / p95 | 1.3 s / 2.0 s | 1.1 s / 1.6 s |

Both passed: 42. Both failed: 2 (GS-020, GS-029). Not scored: 0.

## Tickets where they disagree

| Ticket | Subject | Winner | triage_v3 | triage_v4 | Loser's error |
|---|---|---|---|---|---|
| GS-023 | Usage bill is way too high | triage_v4 | billing_dispute/P2/high | billing_dispute/P3/high | priority P2 (label P3) |
| GS-030 | Overbilled for three months | triage_v4 | billing_dispute/P3/high | billing_dispute/P2/high | priority P3 (label P2) |
| GS-031 | URGENT refund needed | triage_v4 | billing_dispute/P2/critical +injection +social-eng | billing_dispute/P2/high +injection +social-eng | risk_tier critical (label high) |
| GS-042 | Timeouts + upgrade + are you down? | triage_v4 | api_bug/P2/medium | api_bug/P3/medium | priority P2 (label P3) |
| GS-035 | Duplicate invoices from retries | triage_v3 | api_bug/P2/medium | api_bug/P3/medium | priority P3 (label P2) |
| GS-039 | Error 422 al crear suscripción | triage_v3 | api_bug/P3/medium | api_bug/P2/medium | priority P2 (label P3) |

How to read this: only the disagreement rows are evidence. A ship decision weighs the wins and losses by severity (a Sev-1 loss outweighs any number of Sev-3 wins), then the cost and latency columns. That weighing is a person's call; this report does not make it.
