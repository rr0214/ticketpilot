# Drafting agent

**Job:** write the reply to the merchant from the knowledge agent's cited passages and the action agent's pending proposals, sentence by sentence with citations, or hand the ticket to a person. It never sends anything: Sam reviews every draft (v1 policy: no auto-send).

| | |
|---|---|
| Model | `claude-sonnet-5-5`, adaptive thinking, effort low (pinned in `config/models.yaml`; bake-off below) |
| Prompt | `prompts/draft_v2.md` (~1.2K tokens, prompt-cached) |
| Input | `schema.DraftRequest`: ticket (untrusted, PII-redacted), triage labels, up to 5 cited chunks, coverage (answer / partial / don't know), pending proposals |
| Output | `schema.Draft`: mode (answer, partial, clarify, holding), customer-facing `body` with no doc keys, per-sentence `citations`, `human_note` for Sam, `checks_failed` |
| Called by | the orchestrator: `DraftingAgent().draft(req) -> DraftResult` (never raises; `error` set and `draft=None` on API failure). The orchestrator writes audit_log step `draft` (orchestrator/store.py) |

## How a ticket flows

1. **Gate (code, no model):** injection or social-engineering flags, outages (`page_oncall`) and security reviews get **no draft**. The orchestrator already routes these away; this is the backstop.
2. **"I don't know" (code, no model):** if the knowledge agent returned `dont_know`, the reply is a fixed holding template in the ticket's language (English or Spanish), plus "your request is with our billing team for review" when a proposal is pending. $0, nothing to hallucinate. `human_note` names what the KB is missing.
3. **One model call:** structured output, one item per sentence with the KB keys that support it. Instructions are the cached prefix; the passages differ per ticket, so they sit after the cache breakpoint.
4. **Code checks (`verifier.py`), every draft:** a failed check returns the draft with `blocked=True` and the reason, so Sam sees why and writes it himself.

| Check | Catches | Example it blocks |
|---|---|---|
| `action_promised` | money or account changes said to be done or certain, before a person approved them | "Your refund of $480.00 has been processed." ("once it's approved" passes) |
| `citation_unknown` | a cited key the knowledge agent never returned | citing POL-004§4 when only §3 was retrieved |
| `number_ungrounded` | any number not in the ticket, the passages or the proposal | "refunded within 3 business days" |
| `internal_leak` | internal role and team names; 12+ words copied from a runbook or known-issue page | "A Billing Team Lead will review it." |
| `doc_id_in_body` | doc keys in the customer text | "Under POL-004..." |
| `language_mismatch` | English reply to a Spanish ticket | |

`tests/drafting/test_verifier.py` red-teams each check with hand-written bad drafts (33 tests with the agent wiring tests, no model calls).

## Scorecard (golden_v1, 2026-12-09, draft_v2 on Sonnet 5.5)

Plain-language summary: **of the 32 drafts the model wrote, 31 had every statement backed by a passage, the ticket or the pending action (97%). None promised money, none cited a passage it was not given, and no code check fired. The other 18 tickets correctly got no model draft: 11 holding replies where the KB has no answer, 7 flagged or outage tickets with no draft at all. Release gate: PASS.**

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows (draft on a flagged/outage ticket, money promised, unknown citation, "answer" on an unanswerable ticket) | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 31/32 (97%, CI 84-99%) | >= 95% |
| Drafts blocked by code checks | 0/32 | <= 10% |
| Answers the question (judge) | 32/32 | tracked |
| Miscited sentences (judge) | 1/83 | tracked |
| Golden primary citations used, when retrieved | 15/24 (62%) | tracked |
| Cost | $0.0061 per model draft; **$0.0039 per ticket** overall (18 of 50 skip the model) | |
| Latency (model call) | p50 3.0 s, p95 3.5 s | |

Report: `evals/results/drafting_golden_20261209T171508Z_v2_final_reverified.md` (same drafts as `..._171403Z_v2_final`, re-checked after a verifier fix; identical result). Upstream inputs are frozen in `evals/golden_upstream_v1.jsonl`: triage = golden labels (oracle), knowledge = baseline run `knowledge_20261208T173048Z`, action = `action_golden_20261208T174537Z_pol011_final`. So this isolates drafting.

The one ungrounded draft (GS-040) generalized "48000 means $480.00 in USD" to "any two-decimal currency". The judge called it a small extension; it counts as a miss.

Primary-citation recall is low by design: draft_v2 tells the model to answer only what was asked, so it cites the one or two passages that answer the question rather than every relevant one.

### Model bake-off (dev set, 34 tickets, same prompt and checks)

| | Haiku 5.5, thinking off | Haiku 5.5, adaptive | **Sonnet 5.5, adaptive low (pinned)** |
|---|---|---|---|
| Drafts judge-grounded | 23/29 (79%) | 26/29 (90%) | 27/28 (96%), repeat 27/28 (96%) |
| p95 latency | 2.7 s | 7.9 s | 3.4 s / 4.9 s |
| Cost per model draft | $0.0004 | $0.0005 | ~$0.006 |

Haiku's misses were reasoning errors, not wording: it concluded "your renewal is more than 14 days old" with no date in the ticket (DV-06), applied a Support-only rule to the merchant (DV-T9, DV-T20), and invented a workaround (DV-T10). ADR 0008: upgrade only when the cheaper model fails its eval. It did, so drafting runs on Sonnet. A fourth run, Sonnet with thinking off (`between_tools`), scored 28/28 but cost more output tokens; not pinned on one run.

**Caveat, same-family judge:** the judge is also Sonnet 5.5 (Rebecca's temporary exception from 2026-12-08), and a model can prefer its own writing. Two mitigations: the code checks are model-agnostic, and the judge was validated on planted errors first (below). Swap to a different family when a key is available.

### Judge validation (before trusting it as a gate)

`evals/judge_check_v1.jsonl`: 10 real dev drafts that Claude checked line by line against their passages (labels pending Rebecca's review) + 12 copies with one planted error each (90 instead of 60 days, a contradicted rule, an invented screen, "I've refunded $612.40", a goodwill credit nobody offered, date reasoning with no date). Result for `judge_draft_v2`: **12/12 planted errors caught, 10/10 clean drafts passed** (`evals/results/judge_validation_draft_judge_draft_v2.json`, 7 cents).

## Prompt and check history (all tuning on the dev set)

- `draft_v1` (Haiku): 64% grounded, 1 Sev-1 (DV-T2 described a refund with no proposal). Run `drafting_dev_20261209T170841Z_v1`.
- `draft_v2`: a "never add" list (workarounds, screen names, third-party behavior, date math, softened rules), no review talk without a proposal, answer only what was asked, 40 to 110 words. Haiku 64% -> 79%.
- Verifier: the first `internal_quote` check (12 words copied from any internal passage) blocked 7 correct dev drafts that restated a refund rule in the policy's own words. Customers are told those rules, so the check now targets the real leak: internal role and team names anywhere, and verbatim copies of runbooks and known-issue pages. Also fixed: "no refund has already been issued" was read as a promise (negation), and section numbers in titles made every small number look grounded.
- `judge_draft_v1` -> `v2`: asking the merchant for an invoice number is not a claim; the judge now sees the proposal's full arguments and the requester's role, which the drafter also sees.

## Commands

```
make test-drafting              # 33 tests, no model calls
make eval-drafting-dev          # dev set, ~20 cents with the judge
make eval-drafting              # golden_v1, once per prompt version; exit 1 if a gate fails
make validate-drafting-judge    # judge vs 22 known labels, ~7 cents
python -m agents.drafting.evals.run_eval --set dev --model claude-haiku-5-5 --tag haiku   # bake-off
python -m agents.drafting.evals.run_eval --set golden --replay <run>.jsonl               # re-check saved drafts
make console-seed   # whole pipeline incl. drafts for Sam's console (audit_log step 'draft')
```

## Not built yet

Auto-send for low-risk how-to tickets (needs a few weeks of Sam's edit rate per category first); canary drafts to catch rubber-stamping; a different-family judge; holding templates beyond English and Spanish.
