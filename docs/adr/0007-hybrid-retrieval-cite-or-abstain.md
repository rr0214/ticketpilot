# ADR 0007: Hybrid retrieval, cite or say "I don't know"

- Status: Accepted, decision-log row pending (stated in the source-of-truth Architecture section)
- Date: 2026-12-08
- Supersedes: the earlier proposal of Postgres full-text search first, vectors only if needed

## Decision
The Knowledge agent retrieves with BM25-style keyword search plus embeddings in one Postgres query (ADR 0005), reranks, and passes only the top 3 to 5 chunks to the Drafting agent. The Drafting agent writes only from cited chunks. If nothing relevant is found, the system says it does not know and escalates.

## Why
- Billing support mixes exact terms (invoice ids, error codes, plan names) that keyword search handles well with paraphrased questions that embeddings handle well. Hybrid covers both.
- The reranker lets us send fewer, better chunks, which cuts input tokens and improves groundedness.
- "I don't know" over guessing: a confident wrong policy answer costs real money.

## Alternative rejected
Full-text search only, adding vectors later. Cheaper (no embedding calls) but the Ledgerly knowledge base is small, so embedding cost is negligible, and pgvector is already in the stack.

## Measured by
Retrieval recall and groundedness (faithfulness to cited chunks) on the golden set.

## Revisit trigger
If the reranker's latency pushes a full cited draft past about 4 seconds, or recall is no better than keyword search alone.
