-- Bug handoff: one engineering bug per real defect, and the list of customers who hit it.
--
--   bugs          the mock bug tracker (stands in for Jira). Only a named human can put a bug in it.
--   bug_handoffs  one row per support ticket that was checked: linked to a bug, waiting for Sam, or not our bug.
--
-- The customer count is never stored. It is counted from bug_handoffs on every read, so it cannot drift from the
-- list of customers behind it. IDs continue the scheme the knowledge base already uses (KI-001 names ENG-4471).

create sequence bug_number start 4472;

create table bugs (
  id           text primary key default 'ENG-' || nextval('bug_number'),
  title        text not null check (length(trim(title)) > 0),
  area         text not null,                    -- webhooks, sdk, invoices, ... (orchestrator/bug_match.py)
  error_code   text,                             -- a specific API error code; the only thing code matches on by itself
  http_status  text,
  kb_refs      text[] not null default '{}',     -- KB documents about this bug, e.g. {KI-001,TS-002}
  summary      text not null,
  report       jsonb not null default '{}',      -- what engineering needs (runbook RB-004 section 2)
  status       text not null default 'open' check (status in ('open', 'fixed')),
  created_by   text not null check (created_by like 'human:_%'),   -- agents propose bugs, people log them
  created_at   timestamptz not null default now(),
  fixed_by     text check (fixed_by like 'human:_%'),
  fixed_at     timestamptz,
  check ((status = 'fixed') = (fixed_by is not null and fixed_at is not null))
);
create index bugs_open_idx on bugs (area) where status = 'open';

create table bug_handoffs (
  ticket_id    text primary key references tickets(id),     -- one ticket counts once, however often it is re-run
  status       text not null check (status in ('pending', 'linked', 'not_a_bug')),
  match        text not null check (match in ('clear', 'unsure', 'new', 'none')),   -- what the check found
  reason       text not null,                               -- one plain sentence for Sam
  bug_id       text references bugs(id),
  signature    jsonb not null,                              -- area, error_code, http_status, words, kb_refs
  candidates   text[] not null default '{}',                -- closest open bugs, best first
  not_bugs     text[] not null default '{}',                -- bugs a person said this is NOT; never linked again
  report       jsonb not null,                              -- the drafted bug report
  language     text not null default 'en',
  update_by    date,                                        -- the update we promised the customer (never a fix date)
  decided_by   text,
  decided_at   timestamptz,
  created_at   timestamptz not null default now(),
  check ((status = 'linked') = (bug_id is not null)),
  check ((status = 'pending') = (decided_by is null)),
  check ((decided_by is null) = (decided_at is null)),
  -- Code may link only a clear match. Everything else needs a person.
  check (status <> 'linked' or decided_by like 'human:_%' or (decided_by = 'system:bug_match' and match = 'clear')),
  check (not (bug_id = any (not_bugs)))
);
create index bug_handoffs_bug_idx on bug_handoffs (bug_id) where status = 'linked';
