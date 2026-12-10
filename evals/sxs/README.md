# Side-by-side (SxS) evals

**What it answers:** "Is variant B really better than variant A, on the same tickets, and what does it cost?"
A variant is anything you can run twice: a prompt version (triage_v3 vs triage_v4), a model (Haiku vs Sonnet), a setting.

## The three tools

| Tool | Use it for | Cost |
|---|---|---|
| `compare.py` | Outputs with a right answer (triage labels, routes, a pass/fail judge). Pairs two saved runs ticket by ticket: wins, losses, ties, exact McNemar p-value, cost and latency per variant. `--aa` adds a noise floor. | $0, no model calls |
| `pairwise_judge.py` | Outputs with no single right answer (draft replies). An LLM judge picks the better of two drafts, **in both orders**; if its pick follows the position, the pair is a tie. | ~$0.01 per 34 pairs (Haiku), ~$0.21 (Sonnet) |
| `human_picks.py` | Checking the judge. A blinded 10-pair sample a person picks from, then agreement per judge. | a person's 15 minutes |

```
make sxs A=evals/results/e2e_..._v3.jsonl B=evals/results/e2e_..._v4.jsonl LA=triage_v3 LB=triage_v4
make sxs-pairwise A=<drafting run A>.jsonl B=<drafting run B>.jsonl LA=haiku LB=sonnet
python -m evals.sxs.human_picks score --name haiku_vs_sonnet_dev --judge evals/results/sxs_pairwise_dev_haiku_vs_sonnet_haiku.jsonl --judge evals/results/sxs_pairwise_dev_haiku_vs_sonnet_sonnet.jsonl
```

To compare two new variants, run the agent's eval twice with its existing flags (`--prompt`, `--model`), then `make sxs`.

## How to read a result (worked example: triage_v3 vs triage_v4, end to end)

[Report](../results/sxs_e2e_triage_v3_vs_triage_v4.md). 47/50 vs 48/50 looks like progress. Paired, it is 3 tickets:
v4 won GS-023 and GS-050, lost GS-047. Exact McNemar p = 1.0. And re-running v3 with nothing that affects routing
changed flipped GS-008 and GS-016: the "gain" is the size of the noise. Golden_v1 at 50 tickets can only show a
difference when one side wins at least 6 disagreements and loses none.

So triage_v4 is justified by **what** it fixed (written-policy gaps; tkt_0010 paged in 3/3 runs; dev misses 6-7 -> 1
of 32), not by the golden delta. That is the honest claim.

## Why the judge needs a person (worked example: Haiku vs Sonnet drafts)

Same 34 dev tickets, same drafts, two judges:

| Judge | Haiku drafts won | Sonnet drafts won | Ties | Order flips | Cost |
|---|---|---|---|---|---|
| Haiku 5.5 | 16 | 4 (p = 0.012) | 14 | 6 of 28 | $0.011 |
| Sonnet 5.5 | 7 | 8 (p = 1.0) | 19 | 4 of 28 | $0.213 |

The Haiku judge's "significant" 16-4 win for Haiku drafts vanishes under the Sonnet judge (7-8). That fits a
known LLM-judge bias, self-preference (a model likes text that reads like its own), but it could also be the Sonnet
judge missing something real. The two agree on 20 of
34 and pick opposite drafts on DV-T3, DV-T15 and DV-07. A "significant" result from an unchecked judge can be the
judge, not the product. The tiebreak is a person: `evals/sxs/human/haiku_vs_sonnet_dev/pairs.md` (10 blinded pairs,
including DV-T3 and DV-T15).

## Design choices

- **Paired, not two accuracies.** Both variants see the same tickets; only disagreements carry evidence.
- **Exact test.** Counts are tiny (3 to 20 disagreements), where chi-square approximations are wrong.
- **Both orders.** LLM judges favor a position; an order-dependent pick is a tie, and the flip rate is reported.
- **Same definition of "pass" as each agent's own eval** (`adapters.py`), so SxS never invents a second scorecard.
- **No ship decision in code.** How to weigh a Sev-1 loss against Sev-3 wins, and which judge to trust, are a person's call.
