-- Knowledge agent (RAG): citation keys, lifecycle and audience metadata, 256-dim embeddings, weighted keyword index.
--
-- Why each change:
--   documents.doc_key / doc_chunks.citation_key  The KB's stable ids (POL-004, POL-004§2). golden_v1 labels and
--                                                 every drafted citation use them, so they are the join key.
--   documents.status / superseded_by             Superseded docs stay in the corpus for audit history (POL-002)
--                                                 but retrieval must never return them (trap T1).
--   documents.audience                           customer | internal. Internal chunks may guide a draft but must
--                                                 not be quoted to a merchant (trap T25).
--   embedding vector(256)                        One column for both supported embedders: the local WordLlama
--                                                 model (256-dim) and voyage-3.5 at output_dimension=256
--                                                 (Matryoshka). Switching embedder = re-run ingestion, no migration.
--                                                 embedding_model is stored per row, so a mixed state is detectable.
--   tsv weighted                                 Section titles (weight A) outrank body text (weight B).
-- The tables hold only derived data (re-built from kb/ by agents/knowledge/ingest.py), so changing them is safe.

alter table documents drop constraint if exists documents_doc_type_check;
alter table documents
  add column doc_key       text unique,                       -- POL-004
  add column status        text not null default 'current' check (status in ('current', 'superseded', 'draft')),
  add column superseded_by text,                              -- POL-001
  add column audience      text not null default 'customer' check (audience in ('customer', 'internal')),
  add column source_path   text,                              -- kb/policies/POL-004-duplicate-charges.md
  add column content_sha   text,                              -- skip re-embedding unchanged docs
  add constraint documents_doc_type_check check (doc_type in (
    'policy', 'how-to', 'api-reference', 'troubleshooting', 'runbook', 'known-issue', 'reference',
    'help', 'api'));                                          -- last two: original values, kept for compatibility
alter table documents
  add constraint superseded_needs_successor check (status <> 'superseded' or superseded_by is not null);

drop index if exists doc_chunks_embedding_idx;
alter table doc_chunks drop column embedding;
alter table doc_chunks drop column tsv;
alter table doc_chunks
  add column citation_key  text unique,                       -- POL-004§2
  add column section_title text,
  add column embedding     vector(256),
  add column tsv           tsvector generated always as (
    setweight(to_tsvector('english', coalesce(section_title, '')), 'A') ||
    setweight(to_tsvector('english', content), 'B')) stored;
create index doc_chunks_tsv_idx on doc_chunks using gin (tsv);
-- HNSW at ~250 chunks is not needed for speed (a scan is < 5 ms) but keeps the query plan the same as at 100K.
create index doc_chunks_embedding_idx on doc_chunks using hnsw (embedding vector_cosine_ops);

-- What retrieval is allowed to see. Filtering in a view (not in each query) means no caller can forget it.
create view retrievable_chunks as
select c.id, c.citation_key, c.section_title, c.content, c.token_count, c.tsv, c.embedding, c.embedding_model,
       d.doc_key, d.title as doc_title, d.doc_type, d.audience, d.status
from doc_chunks c
join documents d on d.id = c.document_id
where d.status = 'current';
