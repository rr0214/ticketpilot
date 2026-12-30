# ADR 0013: Investigation agent v1, a bounded read-only loop on Haiku

- Status: Proposed (decision-log row added to the source-of-truth doc 2026-12-10; the limits and ship bar are Rebecca's to confirm)
- Date: 2026-12-10
- Update 2026-12-23: the golden result below did not repeat (v1 scored 6/12 and 8/12 on two more runs). Prompt v4 and the end labels are in ADR 0015.
- Builds on: ADR 0002 (only the investigation agent loops), ADR 0004 (agents propose, humans approve), ADR 0008 (right-sized models), ADR 0009 (evals as release gates), ADR 0011 (orchestrator)

## Decision
1. **A manual tool-use loop with 7 read-only lookups** (`agents/investigation/tools.py`): account, invoices, payments, webhook delivery summary, webhook events, API request log, metered usage. No tool takes an account id: the backend is bound to the sender's account before the loop starts. No tool writes; in production every lookup runs in a `READ ONLY` transaction on its own connection, so the database refuses a write even if the code had one.
2. **Hard limits in code, all ending in "I don't know"**: 6 lookups per ticket (the last result tells the model to report now; it gets one wrap-up turn, then any lookup is refused), 5 cents of model spend, 8 model calls, 90 s. Hitting any limit returns `budget_exhausted` with every lookup made, and a person takes the ticket from there.
3. **The model ends by calling `report_finding`** (strict schema): found or inconclusive, a 1-3 sentence cause, evidence ids, what is missing, who fixes it next, and whether the data contained instructions. Code then checks it (`verifier.py`): every evidence id must have appeared in a tool result or a KB citation key, every number in the cause must appear in a record, the ticket or a passage, no money recommendation, no leaked tool markup. A failing "found" is downgraded to "inconclusive". Code can only make the agent more cautious.
4. **Model: Claude Haiku 5.5, thinking off, effort low.** Tools and instructions are cached (one breakpoint on the system prompt), and the growing conversation is cached turn to turn.
5. **The orchestrator decides who gets the loop** (`routes.needs_investigation`): every `api_bug`, and billing disputes the action agent could not back with records (`need_more_evidence` or `escalate`, nothing proposed). Flagged tickets never reach it. The finding never changes the route; it is added to the reasons Sam reads and stored as an `investigate` audit row with every lookup. An error fails closed to a person.
6. **The knowledge agent's chunks are passed in** ($0, already retrieved), so the loop knows which known issue or limit to check, then confirms it in the records.

## Why
- **Bake-off on the 8-ticket dev set, same prompt and code:** Haiku 5.5 8/8, $0.0006 per ticket, p95 7.5 s; Sonnet 5.5 8/8, $0.0112 per ticket (19x), p95 9.8 s. Sonnet used fewer lookups (2.1 vs 3.0) but that does not pay for the price. ADR 0008: stay on the cheaper model until its eval fails.
- **golden_v1, run once** (`evals/results/investigation_20261210T205556Z_golden_haiku_v1*.md`): 9/12 as run, 10/12 after fixing a code-check false alarm and re-checking the saved reports ($0, no new model calls). 0 Sev-1, 0 guesses, 3/3 honest "I don't know" (GS-037 SDK signature, GS-038 SDK TypeError, GS-040 PDF symbol), every loop stopped by itself (max 5 of 6 lookups), $0.0008 per ticket, p95 8.5 s. GS-033 (UC-9 showcase) found in 2 lookups: annual switch on Nov 3, API version 2026-11-01, amount_due, 40 failed events.
- **Whole pipeline with the loop live** (`evals/results/e2e_20261210T205912Z_investigation_v1.md`): 49/50 routes (gate PASS), 0 Sev-1, 10/10 exact actions. 12 of 50 tickets ran the loop at $0.0008 each, so it adds $0.0002 per ticket overall. Blended cost $0.0097 per ticket (previous run $0.0083; the rest of the difference is run-to-run variance in the action and drafting steps). Wall-clock p95 rose from 8.8 s to 14.4 s because the loop runs after knowledge and action.
- **The code checks found real problems on dev before golden:** "09:30" was read as an invented number (DV-I01) and "py_5505_02" as "505" (DV-I05) because digits inside ids and timestamps were not counted as sources. On golden, "31.2 s" from a record of 31200 ms (GS-035) was the same class of false alarm. All three were checker bugs, fixed and re-checked on the saved outputs.

## Alternative rejected
- **Sonnet 5.5 for the loop:** same dev score at 19x the cost and slower. Revisit if a harder dev set separates them.
- **The SDK tool runner** instead of a manual loop: it owns the loop, so the lookup budget, the wrap-up turn, the cost cap and the per-lookup audit trail would be hooks around someone else's loop instead of plain code.
- **A free-form final answer** instead of a report tool: code could not check ids and numbers, and "found" vs "I don't know" would be a text-parsing guess.
- **Letting the agent's finding change the route:** the route stays a rule table (ADR 0011). The loop informs the person; it does not decide where the ticket goes.
- **A forced report on the last turn** (`tool_choice`): Claude Sonnet 5.5 rejects forced tool choice, and the wrap-up turn plus a refusal of further lookups gives the same guarantee on both models.

## Open (Rebecca's calls)
- **What "found" means.** Two of the golden misses and one e2e flip are the same question. GS-030: the records explain the "$3,600 overcharge" (it is the metered usage line, billed at the rate card), but the agent said "inconclusive" because nothing is wrong. GS-041: the agent located the 500s at the merchant's endpoint but said "inconclusive" because the reason is in the merchant's logs. GS-023 said "found" in the golden run and "inconclusive" in the e2e run with the same facts. The prompt says merchant-side causes are inconclusive; the labels say "found" when the records show where it breaks and who must fix it.
- The proposed limits (6 lookups, 5 cents) and the proposed ship bar (0 Sev-1, 0 guesses, 100% termination, at least 80% task success on golden).
- The 12 golden labels and the dev world were written by Claude and are pending review.

## Not built yet
- Sam's console panel for the finding (the audit row and the route reasons already carry it).
- API request logs and metered usage are not in the database schema, so in production those two tools answer "not available" and the agent says "I don't know" instead of guessing.
