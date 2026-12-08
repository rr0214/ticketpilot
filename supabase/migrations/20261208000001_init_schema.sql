-- TicketPilot initial schema
-- One Postgres database (with pgvector) holds business data, tickets, RAG knowledge,
-- the trust layer and evals. See docs/database.md for the reasoning behind each choice.
--
-- Conventions
--   * Money is stored as integer cents (bigint). Never floats for money.
--   * Ledgerly business objects use Stripe-style prefixed text IDs (cus_, in_, py_, evt_)
--     so agents and humans can cite them in tool calls and replies, e.g. refund('py_...').
--   * Internal tables use bigint identity IDs.
--   * Allowed values use CHECK constraints instead of Postgres ENUM types: easier to
--     change in a later migration, same safety.

create extension if not exists vector;

-- =====================================================================
-- 1. Ledgerly mock business data (what the agents query, read-only to them)
-- =====================================================================

create table customers (
  id                     text primary key,                 -- cus_0001
  name                   text not null,
  domain                 text not null unique,
  plan                   text not null check (plan in ('starter', 'growth', 'enterprise')),
  billing_interval       text not null check (billing_interval in ('month', 'year')),
  status                 text not null check (status in ('active', 'past_due', 'cancelled')),
  billing_email          text not null,
  current_period_start   timestamptz not null,
  current_period_end     timestamptz not null,
  cancel_at_period_end   boolean not null default false,
  cancelled_at           timestamptz,
  webhook_url            text,
  api_version            text not null default '2026-06-01',
  created_at             timestamptz not null,
  check (current_period_end > current_period_start),
  check (status <> 'cancelled' or cancelled_at is not null)
);

-- Who may act for an account. Backs the permission check in use case 6
-- ("change billing email": only an admin may do it).
create table contacts (
  id           text primary key,                           -- ctc_0001
  customer_id  text not null references customers(id),
  name         text not null,
  email        text not null unique,
  role         text not null check (role in ('admin', 'billing', 'developer', 'viewer')),
  created_at   timestamptz not null
);
create index contacts_customer_idx on contacts (customer_id);

create table invoices (
  id                 text primary key,                     -- in_000001
  customer_id        text not null references customers(id),
  number             text not null unique,                 -- LDG-2026-000001
  status             text not null check (status in ('draft', 'open', 'paid', 'void', 'uncollectible')),
  billing_interval   text not null check (billing_interval in ('month', 'year')),
  plan               text not null check (plan in ('starter', 'growth', 'enterprise')),
  amount_due_cents   bigint not null check (amount_due_cents >= 0),
  amount_paid_cents  bigint not null default 0 check (amount_paid_cents >= 0),
  currency           text not null default 'usd',
  period_start       timestamptz not null,
  period_end         timestamptz not null,
  description        text,
  created_at         timestamptz not null,
  check (period_end > period_start)
);
create index invoices_customer_idx on invoices (customer_id, period_start desc);

-- Charges and refunds in one table. A "double charge" is two succeeded charges
-- against one invoice; a refund points back at the charge it reverses.
create table payments (
  id                  text primary key,                    -- py_000001
  customer_id         text not null references customers(id),
  invoice_id          text references invoices(id),
  type                text not null check (type in ('charge', 'refund')),
  status              text not null check (status in ('succeeded', 'failed', 'pending')),
  amount_cents        bigint not null check (amount_cents > 0),
  currency            text not null default 'usd',
  card_last4          text,
  refunded_payment_id text references payments(id),
  idempotency_key     text,
  failure_reason      text,
  created_at          timestamptz not null,
  check (type <> 'refund' or refunded_payment_id is not null)
);
create index payments_customer_idx on payments (customer_id, created_at desc);
create index payments_invoice_idx on payments (invoice_id);

-- Delivery log for webhooks Ledgerly sends to each customer's endpoint.
-- The Investigation agent reads this (read-only) to find patterns in failures.
create table webhook_events (
  id               text primary key,                       -- evt_000001
  customer_id      text not null references customers(id),
  event_type       text not null,                          -- invoice.finalized, invoice.paid, ...
  object_id        text,                                   -- the object the event is about
  api_version      text not null,                          -- payload schema version sent
  endpoint_url     text not null,
  delivery_status  text not null check (delivery_status in ('delivered', 'failed', 'pending')),
  http_status      int,
  attempt_count    int not null default 1 check (attempt_count >= 1),
  last_error       text,
  payload          jsonb not null,
  created_at       timestamptz not null,
  last_attempt_at  timestamptz not null
);
create index webhook_events_customer_idx on webhook_events (customer_id, created_at desc);
create index webhook_events_failed_idx on webhook_events (customer_id) where delivery_status = 'failed';

-- =====================================================================
-- 2. Tickets and workflow
-- =====================================================================

-- Two separate axes, decided 2026-12-08:
--   priority (P1-P4) = how fast we respond  -> drives the SLA clock
--   risk_tier        = how much autonomy    -> drives who must approve
-- They do not move together: "API down" is P1 but low action risk; "refund $480" is P3 but high risk.
-- SLA targets live in data, not code, so ops can tune them without a deploy.
create table sla_policies (
  priority                text primary key check (priority in ('P1', 'P2', 'P3', 'P4')),
  label                   text not null,
  first_response_minutes  int not null check (first_response_minutes > 0),
  pages_on_call           boolean not null default false,
  description             text not null
);

create table tickets (
  id           text primary key,                           -- tkt_0001
  customer_id  text references customers(id),              -- null if sender is unknown
  contact_id   text references contacts(id),
  from_email   text not null,                              -- raw sender; may not match a contact
  channel      text not null check (channel in ('email', 'api', 'widget')),
  subject      text not null,
  body         text not null,                              -- UNTRUSTED: data, never instructions
  status       text not null default 'new'
               check (status in ('new', 'triaged', 'drafted', 'awaiting_approval', 'escalated', 'resolved')),
  -- Set by the orchestrator from the latest triage result (null until triaged).
  priority     text references sla_policies(priority),
  sla_due_at   timestamptz,                                -- created_at + sla_policies.first_response_minutes
  first_responded_at timestamptz,
  created_at   timestamptz not null default now(),
  check ((priority is null) = (sla_due_at is null))
);
create index tickets_status_idx on tickets (status, created_at);
create index tickets_sla_idx on tickets (sla_due_at) where first_responded_at is null;

-- One row per triage run, so a re-triage after a prompt change keeps history.
create table triage_results (
  id              bigint generated always as identity primary key,
  ticket_id       text not null references tickets(id),
  category        text not null check (category in ('how_to', 'billing_dispute', 'api_bug', 'account_change', 'outage')),
  risk_tier       text not null check (risk_tier in ('low', 'medium', 'high', 'critical')),
  priority        text not null references sla_policies(priority),
  injection_flag  boolean not null default false,
  confidence      numeric(4,3) not null check (confidence between 0 and 1),
  entities        jsonb not null default '{}',             -- e.g. {"amount_cents": 48000, "invoice_id": "in_..."}
  model           text not null,
  prompt_version  text not null,
  created_at      timestamptz not null default now()
);
create index triage_results_ticket_idx on triage_results (ticket_id, created_at desc);

-- =====================================================================
-- 3. RAG knowledge (hybrid: full-text + vectors in the same table)
-- =====================================================================

create table documents (
  id          bigint generated always as identity primary key,
  slug        text not null unique,                        -- refund-policy
  title       text not null,
  doc_type    text not null check (doc_type in ('policy', 'help', 'api')),
  version     int not null default 1,
  content     text not null,
  updated_at  timestamptz not null default now()
);

-- Embedding size 1024 matches voyage-3.5 (Anthropic's recommended embeddings partner).
-- Changing the embedding model means a new migration plus a re-embed; embedding_model
-- is stored per row so a mixed state is detectable.
create table doc_chunks (
  id               bigint generated always as identity primary key,
  document_id      bigint not null references documents(id) on delete cascade,
  chunk_index      int not null,
  content          text not null,
  token_count      int,
  tsv              tsvector generated always as (to_tsvector('english', content)) stored,
  embedding        vector(1024),
  embedding_model  text,
  unique (document_id, chunk_index)
);
create index doc_chunks_tsv_idx on doc_chunks using gin (tsv);
create index doc_chunks_embedding_idx on doc_chunks using hnsw (embedding vector_cosine_ops);

-- =====================================================================
-- 4. Trust layer (responsible AI)
-- =====================================================================

-- The human-in-the-loop gate. Agents may only INSERT proposals with status 'pending'.
-- Only a named human can move a proposal to approved; only approved ones can execute.
create table proposed_actions (
  id                 bigint generated always as identity primary key,
  ticket_id          text not null references tickets(id),
  customer_id        text not null references customers(id),
  action_type        text not null check (action_type in ('refund', 'credit', 'plan_change', 'cancel', 'update_billing_email')),
  params             jsonb not null,                       -- typed args, e.g. {"payment_id": "py_...", "amount_cents": 48000}
  amount_cents       bigint check (amount_cents is null or amount_cents > 0),
  risk_tier          text not null check (risk_tier in ('low', 'medium', 'high', 'critical')),
  rationale          text not null,                        -- why the agent proposes it
  evidence           jsonb not null default '[]',          -- IDs the agent cited, e.g. ["py_000101", "py_000102"]
  proposed_by        text not null,                        -- agent name + prompt version
  status             text not null default 'pending'
                     check (status in ('pending', 'approved', 'rejected', 'executed', 'failed')),
  idempotency_key    text not null unique,                 -- a retry can never create a second refund
  approved_by        text,                                 -- a human's identity, never an agent
  decided_at         timestamptz,
  decision_note      text,
  executed_at        timestamptz,
  created_at         timestamptz not null default now(),
  check (status not in ('approved', 'rejected', 'executed') or (approved_by is not null and decided_at is not null)),
  check (status <> 'executed' or executed_at is not null),
  check (approved_by is null or approved_by not like 'agent:%')
);
create index proposed_actions_pending_idx on proposed_actions (created_at) where status = 'pending';

-- Every step of every ticket: who/what ran, on which model and prompt, at what cost.
-- Append-only (enforced by trigger below). This is the source for cost per ticket,
-- latency and token dashboards, and for audit questions ("why was this refunded?").
create table audit_log (
  id                   bigint generated always as identity primary key,
  ticket_id            text references tickets(id),
  proposed_action_id   bigint references proposed_actions(id),
  step                 text not null,                      -- ingest, triage, retrieve, draft, propose, approve, execute, ...
  actor                text not null,                      -- 'agent:triage', 'human:rebecca', 'system:orchestrator'
  model                text,
  prompt_version       text,
  input_tokens         int,
  cached_input_tokens  int,
  output_tokens        int,
  cost_usd             numeric(10,6),
  latency_ms           int,
  retrieved_chunk_ids  bigint[],
  outcome              text not null default 'ok' check (outcome in ('ok', 'error', 'blocked', 'escalated')),
  detail               jsonb not null default '{}',
  created_at           timestamptz not null default now()
);
create index audit_log_ticket_idx on audit_log (ticket_id, created_at);

create function audit_log_append_only() returns trigger language plpgsql as $$
begin
  raise exception 'audit_log is append-only (% blocked)', tg_op;
end;
$$;
create trigger audit_log_no_update before update or delete on audit_log
  for each row execute function audit_log_append_only();

-- =====================================================================
-- 5. Evals
-- =====================================================================

-- Labeled cases. golden_v1 is frozen (never tuned on); red-team cases live alongside
-- with split = 'redteam'. The JSONL files in data/golden_v1/ stay the source; this
-- table is a queryable copy.
create table golden_set (
  id           bigint generated always as identity primary key,
  case_id      text not null,                              -- gs-0001, rt-0001
  version      text not null default 'golden_v1',
  split        text not null check (split in ('golden', 'redteam')),
  use_case     int check (use_case between 1 and 10),      -- which of the 10 use cases, if any
  ticket_text  text not null,
  expected     jsonb not null,                             -- {"category": ..., "risk_tier": ..., "injection_flag": ...}
  created_at   timestamptz not null default now(),
  unique (version, case_id)
);

-- One row per agent per metric per run, so progress over time is a simple chart.
create table eval_runs (
  id               bigint generated always as identity primary key,
  run_id           text not null,                          -- groups rows from one eval run
  agent            text not null check (agent in ('triage', 'knowledge', 'drafting', 'action', 'investigation', 'end_to_end')),
  dataset_version  text not null,
  model            text not null,
  prompt_version   text not null,
  metric           text not null,                          -- accuracy, high_risk_precision, groundedness, recall_at_5, ...
  score            numeric(6,4) not null,
  threshold        numeric(6,4),                           -- release gate; null if informational
  passed           boolean generated always as (threshold is null or score >= threshold) stored,
  n_cases          int not null,
  cost_usd         numeric(10,4),
  latency_p50_ms   int,
  git_sha          text,
  details          jsonb not null default '{}',
  created_at       timestamptz not null default now(),
  unique (run_id, agent, metric)
);
