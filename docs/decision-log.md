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
### DL-003 (agent tools): TBD
### DL-004 (guardrails): TBD
