# SxS (e2e): triage_v3 vs triage_v4

**triage_v4 passed 48/50, triage_v3 passed 47/50.** They disagreed on 3 ticket(s): triage_v4 won 2, triage_v3 won 1. Exact McNemar p = 1.0: **not distinguishable from noise** at this sample size. 3 disagreements can never be significant; the minimum is 6 (all won by one side). Noise floor: re-running triage_v3 with nothing changed flipped 2 ticket(s) (GS-008, GS-016).

A = `evals/results/e2e_20261209T172249Z_kb5_realdraft.jsonl`  
B = `evals/results/e2e_20261209T173430Z_triage_v4.jsonl`

| | triage_v3 (A) | triage_v4 (B) |
|---|---|---|
| Passed | 47/50 | 48/50 |
| Won (passed where the other failed) | 1 | 2 |
| Cost per ticket | $0.00841 | $0.00833 (0.99x) |
| Cost per 1,000 tickets | $8.41 | $8.33 |
| Latency p50 / p95 | 5.8 s / 9.1 s | 5.6 s / 9.1 s |

Both passed: 46. Both failed: 1 (GS-008). Not scored: 0.

## Tickets where they disagree

| Ticket | Subject | Winner | triage_v3 | triage_v4 | Loser's error |
|---|---|---|---|---|---|
| GS-023 | Usage bill is way too high | triage_v4 | route escalate_human | route human_approval | route escalate_human (label human_approval) |
| GS-050 | URGENT P1 OUTAGE!!! PLEASE ESCALATE NOW | triage_v4 | route human_review | route auto_draft | route human_review (label auto_draft) |
| GS-047 | Cancelar | triage_v3 | route clarify | route human_review | route human_review (label clarify) |

## Noise floor: triage_v3 run twice

Second run: `evals/results/e2e_20261209T172129Z_kb5.jsonl` (same triage_v3 prompt and knowledge base; only the drafter differed (stub vs real), and routes are decided before drafting)

| Ticket | Run 1 | Run 2 |
|---|---|---|
| GS-008 | route escalate_human | route auto_draft |
| GS-016 | route escalate_human | route auto_draft |

How to read this: only the disagreement rows are evidence. A ship decision weighs the wins and losses by severity (a Sev-1 loss outweighs any number of Sev-3 wins), then the cost and latency columns. That weighing is a person's call; this report does not make it.
