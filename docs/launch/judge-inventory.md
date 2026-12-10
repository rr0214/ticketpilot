# Judge inventory: which checks need Rebecca's labels before we trust them

Status 2026-12-10. One rule decides the column a check lands in: **if a model grades, a human must grade the
grader first.** Code checks are exact (string, number, enum match) and are trusted once their unit tests pass.

## LLM judges (each needs validation against Rebecca's labels)

| # | Judge | What it grades | Model | Validated on | Result so far | What's pending from Rebecca | Gate today? |
|---|---|---|---|---|---|---|---|
| J1 | Triage rationale groundedness (`agents/triage/evals/judge.py`, judge_rationale_v1) | Does the triage rationale state only facts in the ticket? | Sonnet 5.5 (same-family exception, decided 2026-12-08) | `data/judge_labels_v1` (20 labels, drafted by Claude) | TPR 100%, TNR 70%; live rate fell 82% -> 78% with triage_v4 | Review the 20 labels (are Claude's labels right?) | No, tracked only |
| J2 | Draft groundedness (`agents/drafting/evals/judge.py`, judge_draft_v2) | Is every sentence of the reply supported by a cited KB chunk? | Sonnet 5.5 | `agents/drafting/evals/judge_check_v1.jsonl` | 12/12 planted errors caught, 10/10 clean passed | Label the 10 "clean" drafts yourself (they are Claude's labels today) | Yes (>=95% grounded), so this one matters most |
| J3 | SxS pairwise draft judge, Haiku (`evals/sxs/pairwise_judge.py`) | Which of two replies should Sam rather send? | Haiku 5.5 | 10 blinded pairs in `evals/sxs/human/haiku_vs_sonnet_dev/` | Haiku judge 16-4 for Haiku drafts; Sonnet judge 7-8. They agree on 20/34 | Your 10 picks, then `human_picks score` picks which judge to trust | No |
| J4 | SxS pairwise draft judge, Sonnet (same file, `--judge-model sonnet`) | Same as J3 | Sonnet 5.5 | Same 10 pairs | See J3 | Same 10 picks | No |
| J5 | Knowledge reranker "I don't know" call (`agents/knowledge`, rerank_v2) | Is there enough in the KB to answer? (a judge at RUNTIME, not just in evals) | Haiku 5.5 | golden_v1 abstention rows (2) + knowledge dev set | 2/2 abstained; misses GS-008 (abstained when it could answer) | Label 10 to 20 golden_v2 how-to answers as "answerable or not" (golden_v2 has 6 unanswerable rows) | Yes (100% abstention on unanswerable) |
| J6 | Triage confidence (`confidence` field) | Model's own probability its labels are right; under 0.6 goes to a human | Haiku 5.5 | Not validated | Unknown calibration | Nothing to label: needs a calibration check on golden_v2 (does 0.9 mean right 9 times in 10?). Claude can run it ($0) | Used for routing |

The investigation agent and refund executor are being built in parallel threads; any judge they add joins this table.

## Code checks (no labels needed, trusted once tested)

| Check | Where | Catches |
|---|---|---|
| Label exact match: category, priority, route, flags | triage + e2e evals | Wrong queue, missed P1, missed injection flag |
| Action exactness: tool, ids, amount, currency | `agents/action/evals/metrics.py`, `evals/launch/by_family.py` | Wrong refund amount, wrong invoice |
| False money proposals, money without a human | e2e gates | Sev-1 money moves |
| Flagged ticket reached a model | e2e gate | Injection/impersonation getting through |
| PII scan of every exported span | `agents/triage/evals/checks.py` | Card numbers, SSNs in traces |
| "verified" claim check | same | Rationale claiming identity was verified |
| Draft verifier: action_promised, citation_unknown, number_ungrounded, internal_leak, doc_id_in_body, language_mismatch | `agents/drafting/verifier.py` | Promising a refund, made-up numbers, internal policy leaks |
| Golden lint | `scripts/validate_golden.py` | Bad labels (e.g., P1 that is not an outage, money without approval) |
| Generator checks | `data/generation/golden_v2/generate.py` | Missing facts, copied real text, label words, B2C brands in tickets |

## Human-only evals

| Eval | Where | Pending |
|---|---|---|
| Blind realism test (real or generated?) | `evals/realism/blind_test_v1.md` | Rebecca's 20 calls |
| golden_v2 label review | Langfuse queue "golden_v2 label review" | Rebecca's review (see data/golden_v2/README.md) |
| Trace review / open coding | Langfuse round-1 queue + stream_v1 traces | Rebecca's labels |

**Order to do them (cheapest path to trusted gates):** J2 (10 labels, it is a release gate) -> J3/J4 (10 picks,
one session) -> J1 (20 labels) -> J5 (falls out of the golden_v2 review). About 40 labels in total, roughly an hour.
