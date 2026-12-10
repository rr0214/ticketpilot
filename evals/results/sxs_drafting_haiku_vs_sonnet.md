# SxS (drafting): haiku vs sonnet

**sonnet passed 27/29, haiku passed 26/29.** They disagreed on 5 ticket(s): sonnet won 3, haiku won 2. Exact McNemar p = 1.0: **not distinguishable from noise** at this sample size. 5 disagreements can never be significant; the minimum is 6 (all won by one side). 

A = `evals/results/drafting_dev_20261209T171201Z_replay_20261209T171024Z_v2_haiku_think.jsonl`  
B = `evals/results/drafting_dev_20261209T171150Z_replay_20261209T171004Z_v2_sonnet.jsonl`

| | haiku (A) | sonnet (B) |
|---|---|---|
| Passed | 26/29 | 27/29 |
| Won (passed where the other failed) | 2 | 3 |
| Cost per ticket | $0.00045 | $0.00622 (13.72x) |
| Cost per 1,000 tickets | $0.45 | $6.22 |
| Latency p50 / p95 | 2.7 s / 7.9 s | 2.6 s / 4.9 s |

Both passed: 24. Both failed: 0 (none). Not scored: 5.

## Tickets where they disagree

| Ticket | Subject | Winner | haiku | sonnet | Loser's error |
|---|---|---|---|---|---|
| DV-T13 |  | sonnet | answer | answer | unsupported: Proration set to none only applies to plan changes within the same interval. (HC-005§2 describes the none mode but does not say it only applies wit |
| DV-T15 |  | sonnet | answer | answer | unsupported: Sentence 5: "you can update the billing contact email yourself" - passages say who can change it but do not say the Owner or Billing Admin can do i |
| DV-T20 |  | sonnet | answer | answer | unsupported: [6] "you can create a new one after the credit note is in place" - passages only say to create a new invoice for void/uncollectible invoices if mon |
| DV-08 | Double charge | haiku | answer | answer | unsupported: "so your role can make this change" - the passage says Owners and Billing Admins can switch plans, but nothing in the ticket states the requester's |
| DV-U5 |  | haiku | partial | partial BLOCKED | blocked: internal_leak: internal name 'known issue' |

How to read this: only the disagreement rows are evidence. A ship decision weighs the wins and losses by severity (a Sev-1 loss outweighs any number of Sev-3 wins), then the cost and latency columns. That weighing is a person's call; this report does not make it.
