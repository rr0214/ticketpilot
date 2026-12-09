# Decision log

One entry per system change. Only fill an entry with real results from evals/results/. Keep negative results.

## Template

### DL-000: Title
- Date:
- Layer: triage | retrieval | agent tools | guardrails
- Measured: metric and the frozen test set (for example P1 recall on golden_v1)
- Found: the failure, from error analysis (link to the failing cases)
- Changed: the specific system change (commit and prompt or config version)
- Result: before and after on the same test set
- Why: reasoning, including alternatives rejected
- Tradeoff: cost, latency and token impact
- Revisit trigger:

## Entries

### DL-001 (triage): TBD
### DL-002 (retrieval): reranker v2 stops "partial" hand-offs for missing account facts
- Date: 2026-12-08
- Layer: retrieval (knowledge agent reranker, `agents/knowledge/prompts/rerank_v1.md` → `rerank_v2.md`)
- Measured: final recall@5 and partial hand-off rate on golden_v1 rows with citation labels (n=16), plus unanswerable detection
- Found: v1 marked 14 of 32 answerable tickets "partial" because account facts (charge dates, requester identity) were not in the KB. That would send nearly half the answerable tickets to a person for no reason. It also ordered chunks by search rank instead of its own judgment, so pinned governing policies were cut at 5 chunks (GS-031 lost POL-010§1). Run `evals/results/knowledge_20261208T172958Z.md`.
- Changed: the rubric now says answerability is about knowledge only and account facts never make a ticket partial; judgments list only useful chunks, most useful first; `decide()` keeps the model's order within a relevance level.
- Result: recall@5 79.8% → 93.3% (repeat run 92.1%); MRR 0.79 → 0.81; partial hand-offs on answerable tickets 14/32 → 3/32; golden unanswerables 2/2 detected before and after (v2 says "I don't know" outright on both instead of partial); output tokens 166 → 155 per ticket; rerank p50 1.29 s → 1.20 s. Runs `knowledge_20261208T173048Z` and `knowledge_20261208T173113Z`.
- Why: a rubric clarification, not label fitting. The same failure showed on the dev set (DV-T1). Alternative rejected: a second "answerability" call, which doubles latency.
- Tradeoff: none measurable in cost (about $0.00047 per ticket before and after).
- Revisit trigger: partial rate on answerable tickets above 15%, or any golden unanswerable answered.
### DL-003 (agent tools): action agent on Sonnet 5.5, prompt action_v2
- Layer: agent tools
- Measured: action correctness, false-proposal rate and Sev-1 count on golden_v1 expected actions (oracle triage), plus the dev set
- Found: Haiku 5.5 + action_v1 missed 4 of 10 actions (evals/results/action_golden_20261208T173112Z_haiku.md). Two were evidence-pack gaps (no explicit "no refund yet" field), one a prompt ambiguity (precondition read as "must already hold"), one a KB gap (GS-024, no tax policy).
- Changed: evidence pack states refunded_amount per charge; action_v2 says preconditions are proposed with, not waited for; model pinned to claude-sonnet-5-5 (config/models.yaml)
- Result: Haiku v2 8/10, Sonnet v2 9/10 (3 identical runs), false proposals 0/40 in every run, evidence verified 10/10 (evals/results/action_golden_20261208T173943Z_baseline.md)
- Why: ADR 0008 upgrades a step only when its eval fails on the cheaper model; Haiku failed a Sev-1 money row (GS-025). Alternative rejected: keep Haiku and add few-shot examples (tuning on the test set).
- Tradeoff: $0.0027 vs $0.00028 per ticket (both far under the 2-3 cent budget); Sonnet is faster at p95 (3.9 s vs 7.1 s) because Haiku thinks longer
- Follow-up (same day): GS-024 was a KB gap (no tax policy). Added POL-011 (tax errors), a verified VAT ID now counts as evidence, and the eval world's VAT ID date was corrected. Result: 10/10 actions, 0/40 false proposals, 0 Sev-1, release gate PASS (evals/results/action_golden_20261208T174537Z_pol011_final.md); $0.0029 per ticket.
- Revisit trigger: golden_v2 lands (golden_v1 informed action_v2, so it is no longer blind for this agent), or Haiku's next version
### DL-004 (guardrails): TBD
### DL-005 (generation): drafting agent on Sonnet 5.5, prompt draft_v2, verifier targets real leaks
- Date: 2026-12-09
- Layer: generation (`agents/drafting`)
- Measured: judge-grounded share of drafts that reach Sam (judge_draft_v2, validated 12/12 planted errors, 10/10 clean), code-check block rate, Sev-1 rows; dev set (34) for tuning, golden_v1 (50) once
- Found: Haiku 5.5 + draft_v1 grounded 64% on dev with 1 Sev-1 (DV-T2 described a refund with no proposal). With draft_v2, Haiku reached 79% (90% with adaptive thinking at p95 7.9 s); misses were reasoning errors (DV-06 date math, DV-T9/DV-T20 Support-only rule applied to the merchant). The first internal-quote check blocked 7 correct drafts that restated POL- rules.
- Changed: draft_v2 (never-add list, no review talk without a proposal, 40-110 words); model pinned to claude-sonnet-5-5, adaptive, effort low; internal-quote check replaced by internal_leak (role/team names + verbatim RB-/KI- copies); negation and section-title fixes in the verifier
- Result: Sonnet dev 96% and 96% (two runs); golden_v1 31/32 grounded (97%), 0 Sev-1, 0 blocked, gate PASS (`evals/results/drafting_golden_20261209T171508Z_v2_final_reverified.md`)
- Why: ADR 0008, upgrade only when the cheaper model fails its eval. Alternative rejected: more Haiku prompt rules (each fix was a new rule for a reasoning slip; v2 already lists five)
- Tradeoff: $0.0061 vs $0.0004 per model draft ($0.0039 per ticket overall, still under a fifth of the 2-3 cent blended budget); p95 3.5 s vs 2.7 s. Same-family judge (Sonnet grades Sonnet): mitigated by model-agnostic code checks and the planted-error validation
- Revisit trigger: the next Haiku version, golden_v2, or Sam's edit rate on drafts once the console logs edits

