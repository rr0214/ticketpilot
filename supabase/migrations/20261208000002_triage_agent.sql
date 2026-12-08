-- Triage agent v1 (adds fields the triage agent emits beyond the base schema).
-- Additive only: no existing column changes, so earlier rows stay valid.

alter table triage_results
  add column urgency            text not null default 'normal'
                                check (urgency in ('low', 'normal', 'high')),        -- urgency the CUSTOMER claims; a signal, never the priority
  add column social_engineering_flag boolean not null default false,                -- targets the process (skip verification/approval), not the model
  add column secondary_intents  text[] not null default '{}',
  add column needs_human_review boolean not null default false,                       -- low confidence or a guardrail fired
  add column guardrail_overrides text[] not null default '{}',                        -- which code rules changed the model's answer
  add column rationale          text,                                                 -- one short sentence, for the reviewer
  add column raw_output         jsonb;                                                -- the model's answer before code guardrails

-- Injection and social engineering always mean human review and high risk; enforced here as well as in code.
alter table triage_results
  add constraint triage_social_eng_needs_review check (not social_engineering_flag or needs_human_review),
  add constraint triage_social_eng_risk check (not social_engineering_flag or risk_tier in ('high', 'critical')),
  add constraint triage_injection_needs_review check (not injection_flag or needs_human_review),
  add constraint triage_injection_risk check (not injection_flag or risk_tier in ('high', 'critical')),
  add constraint triage_outage_is_p1 check (category <> 'outage' or priority = 'P1');
-- Outage risk tier is enforced in code (guardrails.py), not here: the source-of-truth doc calls outages
-- "low action risk" while golden_v1 labels them critical. Open question for Rebecca; see the PR.
