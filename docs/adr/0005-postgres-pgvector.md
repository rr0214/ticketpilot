# ADR 0005: One Postgres with pgvector

- Status: Accepted
- Date: 2026-12-08

## Decision
One Postgres database with the pgvector extension holds business data, tickets, RAG chunks and embeddings, the trust layer and eval results. Hosted on Supabase or Neon (free tier); runs locally in Docker with the same migration.

## Why
At about 500 docs, pgvector answers vector search in about 10 to 50 ms. Keeping embeddings next to relational data gives transactions and joins (for example, filter chunks by document status in one query), costs $0, and is one fewer system to secure.

## Alternative rejected
A separate vector database such as Pinecone.

## Revisit trigger
Roughly 10M vectors, or a strict retrieval latency SLA that pgvector cannot meet.
