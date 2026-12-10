-- Executor v1: carries out human-approved actions exactly once, with kill switches and a full audit trail.
-- No model is involved anywhere in this migration or in executor/. The database enforces the rules a bug or a
-- compromised worker could otherwise skip:
--   1. the mock Ledgerly ledger honors an Idempotency-Key: one key can only ever create one payment row
--   2. a proposal reaches 'executed' only from 'approved', and only with a matching succeeded execution record
--   3. kill switches: anyone (human or system) can engage one; only a named human can release it; every change audited

-- 1. Ledger-level idempotency (Stripe-style: same key, same result, never a second refund).
create unique index payments_idempotency_key_uniq on payments (idempotency_key) where idempotency_key is not null;

-- 2. Kill switches. scope = 'global' or 'action:<action_type>'. engaged = true means STOP.
create table kill_switches (
  scope       text primary key check (scope = 'global' or scope ~ '^action:[a-z_]+$'),
  engaged     boolean not null default false,
  reason      text,
  changed_by  text not null check (changed_by like 'human:%' or changed_by like 'system:%'),
  changed_at  timestamptz not null default now(),
  check (not engaged or coalesce(length(trim(reason)), 0) > 0)          -- pulling the brake always says why
);

create function kill_switches_guard() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'kill switches cannot be deleted; release one instead';
  end if;
  -- Releasing a switch (engaged -> not engaged) is a human decision. A system can trip a breaker, never reset it.
  if tg_op = 'UPDATE' and old.engaged and not new.engaged and new.changed_by not like 'human:%' then
    raise exception 'only a named human can release the % kill switch', new.scope;
  end if;
  new.changed_at := now();
  return new;
end;
$$;
create trigger kill_switches_guard before insert or update or delete on kill_switches
  for each row execute function kill_switches_guard();

create function kill_switches_audit() returns trigger language plpgsql as $$
begin
  if (tg_op = 'INSERT' and not new.engaged) or (tg_op = 'UPDATE' and old.engaged = new.engaged) then
    return new;                                                         -- no state change, nothing to audit
  end if;
  insert into audit_log (step, actor, outcome, detail)
  values ('kill_switch', new.changed_by, case when new.engaged then 'blocked' else 'ok' end,
          jsonb_build_object('scope', new.scope, 'engaged', new.engaged, 'reason', new.reason));
  return new;
end;
$$;
create trigger kill_switches_audit after insert or update on kill_switches
  for each row execute function kill_switches_audit();

insert into kill_switches (scope, engaged, changed_by) values
  ('global', false, 'system:migration'),
  ('action:refund', false, 'system:migration');

-- 3. The executor's write-ahead record: one row per proposal, written BEFORE money moves.
-- A crash leaves an 'in_progress' row with an expired lease; the next run resumes it with the SAME key.
create table action_executions (
  proposed_action_id  bigint primary key references proposed_actions(id),
  idempotency_key     text not null unique,                 -- sent to Ledgerly as Idempotency-Key
  status              text not null check (status in ('in_progress', 'succeeded', 'failed')),
  attempts            int not null default 1 check (attempts >= 1),
  lease_owner         text,                                 -- worker id holding the lease
  lease_until         timestamptz,                          -- past = the worker died; anyone may resume
  provider_ref        text,                                 -- the refund's payment id at Ledgerly, e.g. py_000179
  replayed            boolean not null default false,       -- true = Ledgerly returned an earlier result for this key
  last_error          text,
  started_at          timestamptz not null default now(),
  finished_at         timestamptz,
  check (status <> 'succeeded' or (provider_ref is not null and finished_at is not null)),
  check (status <> 'failed' or (last_error is not null and finished_at is not null))
);
create index action_executions_inflight_idx on action_executions (lease_until) where status = 'in_progress';

-- A finished execution is final: no un-refunding by UPDATE, no deleting history.
create function action_executions_final() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'action_executions rows cannot be deleted';
  end if;
  if old.status in ('succeeded', 'failed') then
    raise exception 'execution of proposal % is already % and final', old.proposed_action_id, old.status;
  end if;
  if new.idempotency_key <> old.idempotency_key then
    raise exception 'the idempotency key of an execution never changes';
  end if;
  return new;
end;
$$;
create trigger action_executions_final before update or delete on action_executions
  for each row execute function action_executions_final();

-- 4. Proposal status after approval: executed/failed only from approved, and only with a matching record.
create function proposed_actions_execution_guard() returns trigger language plpgsql as $$
declare
  ex record;
  want text := case new.status when 'executed' then 'succeeded' else 'failed' end;
begin
  if new.status in ('executed', 'failed') and old.status is distinct from new.status then
    if old.status <> 'approved' then
      raise exception 'only an approved proposal can be executed or fail execution (was %)', old.status;
    end if;
    select status, idempotency_key into ex from action_executions where proposed_action_id = new.id;
    if ex is null or ex.idempotency_key <> new.idempotency_key
       or ex.status <> want then
      raise exception 'proposal % has no matching % execution record', new.id, new.status;
    end if;
  end if;
  return new;
end;
$$;
create trigger proposed_actions_execution_guard before update of status on proposed_actions
  for each row execute function proposed_actions_execution_guard();
