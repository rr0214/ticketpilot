-- Investigation agent v1: Ledgerly's API request log, the third read-only source the agent loops over
-- (with webhook_events and payments). One row per API call a merchant made to Ledgerly.
-- error_detail is Ledgerly's INTERNAL error text (what an engineer would see in logs), never sent to customers.
create table api_request_log (
  id            text primary key,                         -- req_8f2a (the request_id a merchant quotes)
  customer_id   text not null references customers(id),
  method        text not null check (method in ('GET', 'POST', 'PATCH', 'DELETE')),
  path          text not null,                            -- normalized: /v1/invoices, /v1/invoices/{id}
  http_status   int not null,
  error_code    text,                                     -- public code: internal_error, rate_limited, ...
  error_detail  text,                                     -- internal: stack line / limiter state
  latency_ms    int not null,
  api_version   text not null,
  live_mode     boolean not null default true,
  created_at    timestamptz not null
);
create index api_request_log_customer_idx on api_request_log (customer_id, created_at desc);
create index api_request_log_path_idx on api_request_log (method, path, created_at desc);

-- The agent's database role should be read-only on everything. v1 enforces it per call with a READ ONLY
-- transaction in code (agents/investigation/tools.py); a dedicated role is the production follow-up.
