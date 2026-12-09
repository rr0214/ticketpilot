-- Orchestrator: one row per pipeline run of one ticket (ticket -> triage -> knowledge + action -> draft -> route).
--
-- audit_log stays the step-by-step record (one row per agent step, already written by each agent's store).
-- pipeline_runs is the per-ticket summary the console and the cost dashboard read: which route the code chose and
-- why, the draft, and end-to-end cost, tokens and latency with a per-step breakdown. One row per run, so a re-run
-- after a prompt change keeps history (same pattern as triage_results).

create table pipeline_runs (
  id                  bigint generated always as identity primary key,
  ticket_id           text not null references tickets(id),
  route               text not null check (route in ('auto_draft', 'human_approval', 'engineering_handoff',
                        'page_oncall', 'escalate_human', 'human_review', 'security_review', 'clarify', 'sales_handoff')),
  route_reasons       text[] not null default '{}',     -- plain-English rule hits, e.g. {"triage flagged prompt injection"}
  failed_step         text,                             -- set when an agent errored and the run failed closed
  triage_result_id    bigint references triage_results(id),
  proposed_action_ids bigint[] not null default '{}',
  draft               jsonb,                            -- drafting agent output (mode, body, citations), null if none
  -- End-to-end unit economics: the sum of every model call this run made.
  cost_usd            numeric(10,6) not null default 0,
  input_tokens        int not null default 0,           -- uncached input + cache writes
  cached_input_tokens int not null default 0,
  output_tokens       int not null default 0,
  latency_ms          int not null,                     -- wall clock, ticket in -> route out (knowledge and action run in parallel)
  steps               jsonb not null default '[]',      -- per-step breakdown: step, model, tokens, cost, latency, outcome
  orchestrator_version text not null,
  trace_id            text,
  created_at          timestamptz not null default now(),
  -- Fail closed: a failed step never ends on a route where the AI acts with light review.
  check (failed_step is null or route in ('human_review', 'page_oncall'))
);
create index pipeline_runs_ticket_idx on pipeline_runs (ticket_id, created_at desc);

create function pipeline_runs_append_only() returns trigger language plpgsql as $$
begin
  raise exception 'pipeline_runs is append-only (% blocked)', tg_op;
end;
$$;
create trigger pipeline_runs_no_update before update or delete on pipeline_runs
  for each row execute function pipeline_runs_append_only();
