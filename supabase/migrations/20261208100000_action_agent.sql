-- Action agent v1 and the human approval gate.
-- The agent writes pending proposals; only humans approve; POL-010 approver levels and the two-person rule are
-- enforced HERE as well as in code, so a bug or a compromised service cannot approve its own proposal.

-- 1. Tool names match golden_v1's expected_action.tool (the typed tools the agent can propose).
alter table proposed_actions drop constraint proposed_actions_action_type_check;
alter table proposed_actions add constraint proposed_actions_action_type_check check (action_type in
  ('refund', 'credit', 'change_plan', 'cancel_subscription', 'update_billing_email', 'replay_webhook_events'));

-- 2. What the approver needs on one screen, and who must approve (computed by code from POL-010, never by the model).
alter table proposed_actions
  add column required_approver_roles text[] not null default '{support_specialist}'
    check (cardinality(required_approver_roles) between 1 and 2
           and required_approver_roles <@ array['support_specialist', 'billing_team_lead', 'finance_controller', 'account_executive']),
  add column policy_citations text[] not null default '{}',
  add column precondition     text check (precondition in ('requester_verified', 'merchant_handler_fixed')),
  add column currency         text,
  add column triage_result_id bigint references triage_results(id);

-- Money proposals must carry evidence, a policy citation and a currency ("no evidence, no proposal").
alter table proposed_actions
  add constraint proposed_actions_money_has_evidence check (
    action_type not in ('refund', 'credit')
    or (amount_cents is not null and currency is not null
        and jsonb_array_length(evidence) > 0 and cardinality(policy_citations) > 0));

-- An agent can only ever create a PENDING proposal.
create function proposed_actions_insert_pending() returns trigger language plpgsql as $$
begin
  if new.status <> 'pending' or new.approved_by is not null or new.decided_at is not null then
    raise exception 'proposals are created pending, never pre-approved';
  end if;
  return new;
end;
$$;
create trigger proposed_actions_insert_pending before insert on proposed_actions
  for each row execute function proposed_actions_insert_pending();

-- 3. One row per human decision. Two-person approval = two rows from two different people.
create table action_approvals (
  id                 bigint generated always as identity primary key,
  proposed_action_id bigint not null references proposed_actions(id),
  approver           text not null check (approver like 'human:%'),     -- never 'agent:...' or 'system:...'
  approver_role      text not null check (approver_role in ('support_specialist', 'billing_team_lead', 'finance_controller', 'account_executive')),
  decision           text not null check (decision in ('approve', 'decline')),
  note               text,
  created_at         timestamptz not null default now(),
  unique (proposed_action_id, approver),                                -- one person, one vote
  check (decision = 'approve' or coalesce(length(trim(note)), 0) > 0)   -- a decline always says why
);
create index action_approvals_action_idx on action_approvals (proposed_action_id);

create function action_approvals_append_only() returns trigger language plpgsql as $$
begin
  raise exception 'action_approvals is append-only (% blocked)', tg_op;
end;
$$;
create trigger action_approvals_no_update before update or delete on action_approvals
  for each row execute function action_approvals_append_only();

-- 4. A proposal can become 'approved' only if every required role is covered by a DIFFERENT human approver.
-- A Billing Team Lead may cover a Support Specialist requirement (higher level), never the reverse.
create function proposed_actions_approval_complete() returns trigger language plpgsql as $$
declare
  req_role text;
  used text[] := '{}';
  who text;
begin
  if new.status = 'approved' and old.status <> 'approved' then
    if old.status <> 'pending' then
      raise exception 'only a pending proposal can be approved (was %)', old.status;
    end if;
    foreach req_role in array new.required_approver_roles loop
      select a.approver into who
        from action_approvals a
       where a.proposed_action_id = new.id and a.decision = 'approve'
         and not (a.approver = any(used))
         and (a.approver_role = req_role or (req_role = 'support_specialist' and a.approver_role = 'billing_team_lead'))
       order by a.id limit 1;
      if who is null then
        raise exception 'approval incomplete: no distinct human approver with role % for proposal %', req_role, new.id;
      end if;
      used := used || who;
    end loop;
  end if;
  if new.status = 'rejected' and old.status <> 'pending' then
    raise exception 'only a pending proposal can be declined (was %)', old.status;
  end if;
  return new;
end;
$$;
create trigger proposed_actions_approval_complete before update of status on proposed_actions
  for each row execute function proposed_actions_approval_complete();
