# ADR 0003: Retrieval

Status: Proposed by Claude (principal engineer), awaiting decision from Rebecca and Kiran

## Context
Drafts must be grounded in each tenant's help articles, macros and past resolved tickets, with citations and a hand-off when nothing is found.

## Options considered
- A. Postgres full-text search first, add vectors only if needed.
- B. Hybrid (full-text plus pgvector) from the start.
- C. Vector search only.

## Recommendation
A, with a tenant filter on every query. Measure recall@5 on the golden set. Add pgvector hybrid only if recall@5 is below the 0.8 target and the failures are meaning-based misses.

## Consequences and tradeoffs
- Simplest to build, test and explain, and cheapest (no embedding calls).
- Full-text may miss paraphrased questions. We find out from the eval, not by guessing.
- Keeping retrieval inside Postgres makes row level security and tenant isolation tests straightforward.

## Revisit trigger
Recall@5 below 0.8 after one iteration, or failure analysis shows mostly vocabulary mismatch.
