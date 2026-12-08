# ADR 0010: Knowledge agent v1, cheap retriever plus a small-model reranker that also says "I don't know"

- Status: Accepted (logged in the source-of-truth decision log, 2026-12-08)
- Date: 2026-12-08
- Builds on: ADR 0005 (pgvector), ADR 0007 (hybrid retrieval, cite or abstain), ADR 0008 (right-sized models)

## Decision
1. **Chunk by numbered section** (`##`), one chunk per citation key (`POL-004§2`), with a contextual header (doc id, doc title, section title) prepended before embedding. 41 docs become 193 chunks (about 12.7K tokens in total).
2. **Embedder: WordLlama (local, 256 dimensions)** now, with **voyage-3.5 at 256 dimensions** as a config switch. Both fit the same `vector(256)` column, so switching means re-running ingestion, with no migration.
3. **Hybrid stage 1 in one Postgres query**: weighted full-text search (section titles outrank body text) plus pgvector cosine, fused with reciprocal rank fusion (k=60). It searches only the `retrievable_chunks` view, which excludes superseded docs.
4. **Category-pinned governing policies**: triage's category adds the policies that always apply (approval matrix for disputes, requester verification for account changes, incident runbooks for outages and API bugs) to the reranker's candidates.
5. **Stage 2: Claude Haiku 5.5 as a listwise reranker and abstain judge** in one structured-output call. It returns relevance 2 or 3 for useful chunks and one answerability call: full, partial or none. Code applies the threshold and keeps at most 5 chunks. "none" means "I don't know". An error fails closed to "I don't know".
6. **Non-English tickets only**: one short Haiku call turns the ticket into an English search query before stage 1.

## Why
- The cloud environment blocks Hugging Face and api.voyageai.com, so a transformer embedder or a hosted reranker can't run here today. WordLlama's weights ship inside the pip wheel: about 1 ms per query, $0, and no ticket text leaves our process.
- With a reranker reading 20+ candidates, stage 1 only has to get the right section into the pool, not to the top. Measured: hybrid recall@20 is 82% (stage 1 alone), and the final recall@5 is 93%.
- One reranker call also gives the "I don't know" decision, so abstaining costs nothing extra.
- Pins fix the one thing search can't: a ticket never names the policy that governs it ("refund me $10K" never says "approval matrix"). Without pins, recall@5 drops from 93% to 78% (measured).

## Alternatives rejected
- **voyage-3.5 now**: stronger and multilingual, and Anthropic's recommended embedder, but blocked by the network policy and needs a new key. The whole KB costs under a tenth of a cent to embed, so cost isn't the blocker. It stays one config line away.
- **Cross-encoder reranker (bge-reranker or Voyage rerank-2.5)**: faster (about 100 to 300 ms) but blocked here. It also gives no answerability judgment, so "I don't know" would need a second model or a brittle score threshold.
- **Similarity-score threshold for "I don't know"**: cosine scores from different queries aren't calibrated, and nearby chunks on similar topics score high. That's exactly the trap the unanswerable questions test.
- **Fixed-size token windows**: they break the 1:1 mapping between a chunk and a citation key, so retrieval couldn't be scored exactly and a reviewer couldn't check a citation.

## Tradeoffs
- Latency: the reranker adds about 1.2 s at p50 and 1.9 s at p95. That's inside ADR 0007's 4 s budget for a full cited draft only if drafting stays under about 2 s.
- Cost: about $0.00047 per ticket ($0.47 per 1,000), about 5.4K input and 160 output tokens. The cache only covers the 1.4K-token system prompt, because candidates change on every ticket.

## Revisit when
- Network access to Voyage is allowed: run `eval-knowledge` with `embedding.provider: voyage`. Switch if stage-1 recall@20 improves; then try a smaller rerank pool to cut latency.
- p95 for a full cited draft goes over 4 s: try a cross-encoder for ordering and keep Haiku only for answerability.
- golden_v2 lands with more unanswerable and multi-citation tickets, since golden_v1 has only 2 unanswerable rows.
