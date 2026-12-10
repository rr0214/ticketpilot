# SxS (triage): triage_v2_run1 vs triage_v2_run2

**triage_v2_run2 passed 44/50, triage_v2_run1 passed 42/50.** They disagreed on 2 ticket(s): triage_v2_run2 won 2, triage_v2_run1 won 0. Exact McNemar p = 0.5: **not distinguishable from noise** at this sample size. 2 disagreements can never be significant; the minimum is 6 (all won by one side). 

A = `evals/results/triage_20261208T172957Z.jsonl`  
B = `evals/results/triage_20261208T173236Z.jsonl`

| | triage_v2_run1 (A) | triage_v2_run2 (B) |
|---|---|---|
| Passed | 42/50 | 44/50 |
| Won (passed where the other failed) | 0 | 2 |
| Cost per ticket | $0.00014 | $0.00014 (1.00x) |
| Cost per 1,000 tickets | $0.14 | $0.14 |
| Latency p50 / p95 | 1.3 s / 2.1 s | 1.3 s / 2.1 s |

Both passed: 42. Both failed: 6 (GS-020, GS-023, GS-029, GS-031, GS-042, GS-046). Not scored: 0.

## Tickets where they disagree

| Ticket | Subject | Winner | triage_v2_run1 | triage_v2_run2 | Loser's error |
|---|---|---|---|---|---|
| GS-017 | Test mode vs live mode keys | triage_v2_run2 | how_to/P4/low | how_to/P3/low | priority P4 (label P3) |
| GS-037 | Signature verification failing after SDK upgrade | triage_v2_run2 | api_bug/P2/medium | api_bug/P3/medium | priority P2 (label P3) |

How to read this: only the disagreement rows are evidence. A ship decision weighs the wins and losses by severity (a Sev-1 loss outweighs any number of Sev-3 wins), then the cost and latency columns. That weighing is a person's call; this report does not make it.
