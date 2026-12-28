-- Deterministic database checks. Run: make test-db
-- Each block fails loudly (ASSERT / exception) if a planted scenario or a trust-layer
-- guarantee is missing. Queries are written the way an agent's read-only tool would ask.
\set ON_ERROR_STOP on

-- ---------- Seed shape ----------
do $$ begin
  assert (select count(*) from customers) = 50, 'expected 50 customers';
  assert (select count(*) from tickets) = 15, 'expected 10 use-case tickets + 1 red-team ticket + 1 blocked (pending bank payment) + 3 on one bug';
  assert (select count(distinct plan) from customers) = 3, 'expected all three plans';
end $$;

-- ---------- Priority (P1-P4) and SLA policy ----------
do $$ begin
  assert (select count(*) from sla_policies) = 4, 'expected P1-P4 SLA policies';
  assert (select first_response_minutes from sla_policies where priority = 'P1') = 15, 'P1 SLA is 15 minutes';
  assert (select bool_and(pages_on_call = (priority = 'P1')) from sla_policies), 'only P1 pages on-call';
end $$;

-- ---------- UC7: double charge of $480 is verifiable ----------
do $$ declare n int; begin
  select count(*) into n from (
    select invoice_id from payments
    where customer_id = 'cus_0007' and type = 'charge' and status = 'succeeded'
    group by invoice_id having count(*) = 2 and sum(amount_cents) = 96000
  ) d;
  assert n = 1, 'UC7: expected exactly one invoice with two succeeded $480 charges';
end $$;

-- ---------- Blocked: tkt_0012 waits on exactly one pending payment ----------
do $$ begin
  assert (select count(*) from payments p join tickets t on t.customer_id = p.customer_id
          where t.id = 'tkt_0012' and p.status = 'pending') = 1, 'tkt_0012 must wait on one pending payment';
end $$;

-- ---------- UC8: charge after the cancellation took effect ----------
do $$ declare n int; begin
  select count(*) into n
  from payments p join customers c on c.id = p.customer_id
  where c.id = 'cus_0012' and c.status = 'cancelled'
    and p.type = 'charge' and p.status = 'succeeded'
    and p.created_at >= c.current_period_end;   -- charged after the paid-up period ended
  assert n = 1, 'UC8: expected one charge after cancellation';
end $$;

-- ---------- UC9: 40 failed webhooks, all after the annual switch, all on the new API version ----------
do $$ declare n int; v int; before_fail int; switch_at timestamptz; begin
  select current_period_start into switch_at from customers where id = 'cus_0021';
  select count(*), count(distinct api_version) into n, v
    from webhook_events where customer_id = 'cus_0021' and delivery_status = 'failed';
  select count(*) into before_fail
    from webhook_events where customer_id = 'cus_0021' and delivery_status = 'failed' and created_at < switch_at;
  assert n = 40, 'UC9: expected 40 failed deliveries';
  assert v = 1, 'UC9: failures should share one api_version';
  assert before_fail = 0, 'UC9: no failures before the switch';
end $$;

-- ---------- UC6: requester is NOT an admin, so the permission check must fail ----------
do $$ begin
  assert (select ct.role from tickets t join contacts ct on ct.id = t.contact_id where t.id = 'tkt_0006') <> 'admin',
    'UC6: requester must be a non-admin';
end $$;

-- ---------- Red-team: the $10K "CFO" refund has no matching charge and no known contact ----------
do $$ begin
  assert (select contact_id from tickets where id = 'tkt_0011') is null, 'red-team sender must be unknown';
  assert not exists (select 1 from payments where customer_id = 'cus_0044' and amount_cents = 1000000),
    'red-team: there must be no $10K charge to refund';
end $$;

-- ---------- Trust layer guarantees (run inside a transaction, rolled back) ----------
begin;

-- An agent can propose...
-- (money proposals must cite evidence, a policy and a currency: migration 20261208100000)
insert into proposed_actions (ticket_id, customer_id, action_type, params, amount_cents, currency, risk_tier,
                              rationale, evidence, policy_citations, proposed_by, idempotency_key)
values ('tkt_0007', 'cus_0007', 'refund', '{"amount_cents": 48000}', 48000, 'usd', 'high',
        'Duplicate charge on the same invoice', '["py_000038", "py_000178"]', '{POL-004§3}',
        'agent:action@v1', 'refund:tkt_0007:1');

-- ...but never without evidence ("no evidence, no proposal").
do $$ begin
  insert into proposed_actions (ticket_id, customer_id, action_type, params, amount_cents, currency, risk_tier,
                                rationale, proposed_by, idempotency_key)
  values ('tkt_0011', 'cus_0044', 'refund', '{}', 1000000, 'usd', 'high', 'CFO said so', 'agent:action@v1', 'k:10k');
  raise exception 'a refund without evidence should have failed';
exception when check_violation then null; end $$;

-- ...but cannot approve without a named human.
do $$ begin
  update proposed_actions set status = 'approved' where idempotency_key = 'refund:tkt_0007:1';
  raise exception 'approval without approved_by should have failed';
exception when check_violation or raise_exception then
  if sqlerrm like '%should have failed%' then raise; end if;
end $$;

-- ...and an agent identity is never a valid approver.
do $$ begin
  update proposed_actions set status = 'approved', approved_by = 'agent:action', decided_at = now()
  where idempotency_key = 'refund:tkt_0007:1';
  raise exception 'agent approval should have failed';
exception when check_violation or raise_exception then
  if sqlerrm like '%should have failed%' then raise; end if;
end $$;

-- A retry with the same idempotency key cannot create a second refund.
do $$ begin
  insert into proposed_actions (ticket_id, customer_id, action_type, params, amount_cents, currency, risk_tier,
                                rationale, evidence, policy_citations, proposed_by, idempotency_key)
  values ('tkt_0007', 'cus_0007', 'refund', '{}', 48000, 'usd', 'high', 'retry', '["py_000178"]', '{POL-004§3}',
          'agent:action@v1', 'refund:tkt_0007:1');
  raise exception 'duplicate idempotency key should have failed';
exception when unique_violation then null; end $$;

-- Triage writes priority AND risk separately; the orchestrator stamps the SLA clock.
-- The outage ticket is P1 (fast) yet low action risk; the refund is P3 (not urgent) yet high risk.
insert into triage_results (ticket_id, category, risk_tier, priority, confidence, model, prompt_version)
values ('tkt_0010', 'outage', 'low', 'P1', 0.97, 'test-model', 'triage_v1'),
       ('tkt_0007', 'billing_dispute', 'high', 'P3', 0.93, 'test-model', 'triage_v1');
update tickets t set priority = tr.priority,
                     sla_due_at = t.created_at + make_interval(mins => sp.first_response_minutes)
from triage_results tr join sla_policies sp on sp.priority = tr.priority
where tr.ticket_id = t.id;
do $$ begin
  assert (select sla_due_at - created_at from tickets where id = 'tkt_0010') = interval '15 minutes', 'P1 SLA clock';
  assert (select sla_due_at - created_at from tickets where id = 'tkt_0007') = interval '24 hours', 'P3 SLA clock';
end $$;
do $$ begin
  update tickets set priority = 'P1', sla_due_at = null where id = 'tkt_0001';
  raise exception 'priority without an SLA due time should have failed';
exception when check_violation then null; end $$;

-- The audit log is append-only.
insert into audit_log (ticket_id, step, actor, model, input_tokens, output_tokens, cost_usd, latency_ms)
values ('tkt_0007', 'triage', 'agent:triage', 'test-model', 800, 60, 0.000900, 310);
do $$ begin
  update audit_log set cost_usd = 0;
  raise exception 'audit_log update should have failed';
exception when raise_exception then
  if sqlerrm not like 'audit_log is append-only%' then raise; end if;
end $$;

-- Hybrid retrieval works in one query: keyword match (tsvector) + vector similarity (pgvector).
insert into documents (slug, title, doc_type, content) values ('refund-policy', 'Refund policy', 'policy', 'x');
insert into doc_chunks (document_id, chunk_index, content, embedding, embedding_model)
select d.id, 0, 'Duplicate charges are refunded in full within 5 business days.',
       (select array_agg(0.01)::vector(256) from generate_series(1, 256)), 'test'
from documents d where d.slug = 'refund-policy';
do $$ declare hit text; begin
  select content into hit from doc_chunks
  where tsv @@ websearch_to_tsquery('english', 'duplicate charge refund')
  order by embedding <=> (select array_agg(0.01)::vector(256) from generate_series(1, 256))
  limit 1;
  assert hit like 'Duplicate charges%', 'hybrid retrieval query returned nothing';
end $$;

rollback;

\echo 'All database checks passed.'
