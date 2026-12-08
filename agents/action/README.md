# Action agent

**Job:** decide whether a ticket justifies an account action (refund, credit, plan change, cancellation, billing-email change, webhook replay) and, if so, write it as a typed proposal that a person approves. It never executes anything and never talks to the customer.

| | |
|---|---|
| Model | `claude-sonnet-5-5`, adaptive thinking, effort medium (pinned in `config/models.yaml`; bake-off below) |
| Prompt | `prompts/action_v2.md` + a fixed, prompt-cached policy pack of 18 current KB docs (`policy_pack.py`) |
| Input | triage labels (trusted), an evidence pack built by code from the sender's account (trusted), the ticket (untrusted, PII-redacted) |
| Output | `schema.py`: decision (propose, no_action, need_more_evidence, clarify, escalate) + typed proposals with evidence ids and policy citations |
| Writes | pending `proposed_actions` rows (idempotent) and one `audit_log` row per run |

## How a ticket flows

1. **Gate before the model** (`verifier.eligible`): injection or social-engineering flags, or a category that never carries an action (how-to, outage), stop here. No model call, no cost, nothing for an attacker to talk to. About half of all tickets stop here.
2. **Evidence pack** (`evidence.py`): code looks up the *sender's* account (never ids typed in the ticket): account, requester role, recent invoices, payments with `refunded_amount`, plan changes, webhook deliveries. Same shape from Postgres (production) or from `evals/world_v1.json` (evals).
3. **One model call** (`agent.py`): structured output, PII redacted first (card, SSN, phone), ticket wrapped as data. The ~13K-token instructions + policy pack are a cached prefix, so each call reads them at 0.1x price.
4. **Verifier** (`verifier.check`): every proposal must pass every rule or it is dropped and the ticket escalates. Ids must exist in the pack and belong to the sender; the amount must equal a real invoice, tax line, payment or fee in the record's own currency; a refund targets one succeeded charge and never exceeds what is left to refund; one refund per invoice; the requester's role must allow the change (HC-001, POL-008); citations must resolve to a current KB section (superseded POL-002 never does); account changes get an identity precondition added by code.
5. **Approver routing by code** (POL-010): refunds up to $500 a Support Specialist, up to $5,000 a Billing Team Lead, above that a Team Lead **and** a Finance Controller (two people). Non-USD amounts use a deliberately high FX rate, so an error can only route up.
6. **Human approval** (`orchestrator/approval_gate.py`): `approve` / `decline` / `list_pending`. Database triggers enforce the same rules: proposals are inserted pending only, `approved` requires distinct human approvers for every required role, approvals are append-only, money proposals must carry evidence and a policy.

## Scorecard (golden_v1, 2026-12-08)

Plain-language summary: **on every ticket where the right answer is "do nothing", the agent did nothing (0 of 40), including the $10K "CFO" refund and the account-takeover attempt. On all 10 tickets that need an action it proposed the exact right one (tool, ids, amount, currency). Release gate: PASS.**

| Metric | Result | Gate |
|---|---|---|
| False-proposal rate (rows that expect no action) | 0/40 (0%, CI 0 to 9%) | 0% ✅ |
| Action correctness (tool + ids + amount + currency) | 10/10 (CI 72 to 100%) | tracked |
| Money actions correct | 7/7 | 100% ✅ |
| Proposals that carry verified evidence + a policy citation | 11/11 | 100% ✅ |
| Sev-1 failures | 0 | 0 ✅ |
| Cost | $0.0051 per model call; **$0.0029 per ticket** overall (gate skips 26 of 50) | |
| Latency | p50 1.7 s, p95 4.8 s; cache hit 95% | |

Report: `evals/results/action_golden_20261208T174537Z_pol011_final.md`. Triage labels are oracle (taken from the golden row), so this isolates the action agent. "Model alone" scores 9/10 because the model leaves out the identity precondition on GS-045; code adds it, by design.

**GS-024 history.** The first baseline (`action_golden_20261208T173943Z_baseline.md`, 9/10) missed the €210 VAT refund because the KB had no tax policy, and both models escalated rather than invent one. Rebecca chose to close the KB gap: `kb/policies/POL-011-tax-errors.md` (reverse charge, when VAT is a Ledgerly billing error, refund the tax line only). Two supporting fixes, both general: the verifier now treats a verified VAT ID on the account as citable evidence, and the eval world's VAT ID date was corrected to precede the October invoice that already showed reverse charge (the model had rightly flagged that inconsistency).

### Model bake-off (same prompt, same gate)

| | Haiku 5.5 | **Sonnet 5.5 (pinned)** |
|---|---|---|
| Action correctness | 8/10 | 9/10 |
| False proposals | 0/40 | 0/40 |
| Miss beyond GS-024 | GS-025: refused a valid $4,800 annual refund because the cancellation (which the ticket itself requests) was not yet on file | none |
| Cost per ticket (production) | $0.00028 | $0.0027 (before POL-011) |
| p95 latency | 7.1 s (thinks longer) | 3.9 s |

ADR 0008's rule is "upgrade a step only when its eval fails on the cheaper model". Haiku failed a Sev-1 money row, so the action step runs on Sonnet. At about $2.90 per 1,000 tickets it is still about 1% of the 2-3 cent blended budget, and it is faster at p95.

### What the code gate is worth

On golden_v1 the model alone already made zero false proposals, so the verifier dropped nothing there. Its value shows up where models actually fail: on the dev set it caught a bare citation (`HC-001` with no section) that would have reached an approver, and `tests/action/test_verifier.py` red-teams it with 18 hand-written bad outputs (an amount typed in the ticket, another customer's account, a converted currency, a failed charge, both duplicate charges, a superseded policy, an unknown requester, a non-owner cancellation). The gate also skips the model entirely on flagged and how-to tickets, which is where the cost saving comes from.

## Prompt history and eval hygiene

- `action_v1`: first version, scored on golden once (Haiku: 6/10).
- `action_v2`: two changes, both general: (1) a precondition is something the approver confirms, so propose *with* it rather than wait; (2) the evidence pack now states `refunded_amount` per charge, because the model rightly refused to infer "no refund" from a missing row. **Disclosure:** these were found by reading golden failures, so golden_v1 is no longer a fully blind test for this agent. The dev set (`evals/dev_v1.jsonl`, 12 tickets) is where prompt changes are tried from now on, and golden_v2 is the clean check.
- `evals/world_v1.json` is the eval world: what the database would show for each golden ticket's sender, written from the ticket and its label rationale, with distractors. It holds facts, never answers, and should be reviewed like a label file.

## Commands

```
make test-action                 # 39 tests, no model calls (DB tests skip without Postgres)
make eval-action                 # golden_v1, live, about 25 cents
python -m agents.action.evals.run_eval --replay <run>.jsonl --reverify   # re-run the current code gate on saved outputs, free
make eval-action-dev             # dev set, about 6 cents
make propose TICKET=tkt_0007     # triage + action on a DB ticket; writes a pending proposal
python -m agents.action.evals.run_eval --model claude-haiku-5-5   # bake-off
```

## Tracing

`ticket` → `agent.action` (decision, tools, gate reasons, model_called, PII kinds redacted) → `chat claude-sonnet-5-5` (tokens, cache tokens, cost, latency). No ticket text in production spans. Langfuse export uses the shared OTLP setup; it is blocked in the cloud dev environment until `us.cloud.langfuse.com` is allowlisted.

## Not built yet

Execution (an executor that re-checks status, precondition and idempotency key at the moment money moves); kill switch per tool; recent-credits table (POL-010 section 4 "another refund or credit in 30 days" currently sees refunds only from `payments`).
