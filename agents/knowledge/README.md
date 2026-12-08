# Knowledge agent (RAG) — not built yet (week 3)

**Job:** find the Ledgerly KB passages that answer the ticket, or say "I don't know" and hand off.
Planned: hybrid search (Postgres full-text + pgvector) and a reranker, returning the top 3 to 5 cited chunks.
Evaluated on retrieval recall@5 against `kb_primary_citations` and abstention on unanswerable golden rows.
Folder shape to follow: `agent.py`, `schema.py`, `prompts/`, `evals/`, this README (see `agents/triage/`).
