# Knowledge agent (RAG)

**Job:** find the Ledgerly KB sections a correct answer must cite, or say "I don't know" and hand off. It never writes the reply (that's the Drafting agent) and never acts. Design and tradeoffs: [ADR 0010](../../docs/adr/0010-knowledge-agent-v1.md).

| | |
|---|---|
| Corpus | `kb/` (41 docs) → 193 chunks, one per numbered section, keyed `POL-004§2` |
| Stage 1 (no LLM) | One Postgres query: weighted full-text + pgvector cosine, fused by reciprocal rank (RRF). Searches only `retrievable_chunks` (superseded docs excluded in the view) |
| Embedder | WordLlama 256-dim, local, weights in the pip wheel ($0, about 1 ms). Switch to voyage-3.5 @ 256 dims in `config/models.yaml` |
| Pins | Triage category adds governing policies: disputes → POL-010, account changes → POL-008, outages → RB-001/RB-002, API bugs → RB-001 |
| Stage 2 | `claude-haiku-5-5` listwise reranker + answerability judge (`prompts/rerank_v2.md`, structured output). Code keeps relevance ≥ 2, at most 5 chunks |
| Non-English | One Haiku call writes an English search query first (`prompts/query_translate_v1.md`), only when triage says the ticket isn't English |
| Output | `schema.py` `KnowledgeAnswer`: `outcome` (answer, partial_handoff or dont_know), cited chunks with `audience` (internal chunks guide a draft and are never quoted), `missing` |

## How a ticket flows

1. `agent.py` `HybridRetriever.search` embeds the ticket and runs the hybrid query: about 5 ms.
2. Pinned sections for the triage category are added to the top 20 fused candidates.
3. The reranker reads them, lists only the useful ones (relevance 2 or 3, most useful first) and says whether the KB answers the ticket: full, partial or none.
4. `decide()` (plain code, unit tested) applies the threshold and the cap. "none" or nothing ≥ 2 gives `dont_know`. A reranker error also gives `dont_know` (fail closed).

`partial_handoff` means the KB answers part of the question. Drafting may use the cited part, and a person gets the ticket with `missing` named. Account facts (charges, logs, identity) never make a ticket partial: other agents check those.

## Run it

```bash
make db-load kb-ingest          # schema + KB into Postgres (idempotent; unchanged docs are skipped)
make test-knowledge             # unit + DB tests, no model calls
make eval-knowledge-stage1      # hybrid-search ablation, $0 (runs in CI)
make eval-knowledge             # full eval with the reranker, about 3 cents; exits 1 if a gate fails
```

## How it is evaluated

`evals/run_eval.py` scores **golden_v1** (the release gate) and **`evals/dev_set_v1.jsonl`**: 22 tickets built from `kb/COVERAGE.md` (16 trap questions and 6 unanswerable ones), used for tuning so the frozen golden set isn't tuned against. Each stage is reported separately (keyword only, vector only, hybrid, final), so every layer shows what it adds.

| Gate (golden_v1) | Target |
|---|---|
| final recall@5 (share of required sections delivered) | ≥ 80% |
| final hit@5 (at least one required section delivered) | ≥ 90% |
| unanswerable detected (no confident answer) | 100% |
| superseded leak (POL-002 delivered) | 0% |
| false "I don't know" on answerable tickets | ≤ 10% |

CI runs the free stage-1 gate (hybrid hit@20 ≥ 90%, zero superseded chunks retrievable). The full gate needs an API key, like triage.

Tracing: `agent.knowledge` → `retrieve.hybrid` (retriever span: candidates, embed and search ms) → `chat claude-haiku-5-5` (tokens, cache, cost). It uses the same OpenTelemetry setup as triage (`shared/tracing.py`).
