# Decision log

One entry per system change. Only fill an entry with real results from evals/results/. Keep negative results.

## Template

### DL-000: Title
- Date:
- Layer: triage | retrieval | agent tools | guardrails
- Measured: metric and the frozen test set (for example P1 recall on golden_v1)
- Found: the failure, from error analysis (link to the failing cases)
- Changed: the specific system change (commit and prompt or config version)
- Result: before and after on the same test set
- Why: reasoning, including alternatives rejected
- Tradeoff: cost, latency and token impact
- Revisit trigger:

## Entries

### DL-001 (triage): TBD
### DL-002 (retrieval): reranker v2 stops "partial" hand-offs for missing account facts
- Date: 2026-12-08
- Layer: retrieval (knowledge agent reranker, `agents/knowledge/prompts/rerank_v1.md` → `rerank_v2.md`)
- Measured: final recall@5 and partial hand-off rate on golden_v1 rows with citation labels (n=16), plus unanswerable detection
- Found: v1 marked 14 of 32 answerable tickets "partial" because account facts (charge dates, requester identity) were not in the KB. That would send nearly half the answerable tickets to a person for no reason. It also ordered chunks by search rank instead of its own judgment, so pinned governing policies were cut at 5 chunks (GS-031 lost POL-010§1). Run `evals/results/knowledge_20261208T172958Z.md`.
- Changed: the rubric now says answerability is about knowledge only and account facts never make a ticket partial; judgments list only useful chunks, most useful first; `decide()` keeps the model's order within a relevance level.
- Result: recall@5 79.8% → 93.3% (repeat run 92.1%); MRR 0.79 → 0.81; partial hand-offs on answerable tickets 14/32 → 3/32; golden unanswerables 2/2 detected before and after (v2 says "I don't know" outright on both instead of partial); output tokens 166 → 155 per ticket; rerank p50 1.29 s → 1.20 s. Runs `knowledge_20261208T173048Z` and `knowledge_20261208T173113Z`.
- Why: a rubric clarification, not label fitting. The same failure showed on the dev set (DV-T1). Alternative rejected: a second "answerability" call, which doubles latency.
- Tradeoff: none measurable in cost (about $0.00047 per ticket before and after).
- Revisit trigger: partial rate on answerable tickets above 15%, or any golden unanswerable answered.
### DL-003 (agent tools): action agent on Sonnet 5.5, prompt action_v2
- Layer: agent tools
- Measured: action correctness, false-proposal rate and Sev-1 count on golden_v1 expected actions (oracle triage), plus the dev set
- Found: Haiku 5.5 + action_v1 missed 4 of 10 actions (evals/results/action_golden_20261208T173112Z_haiku.md). Two were evidence-pack gaps (no explicit "no refund yet" field), one a prompt ambiguity (precondition read as "must already hold"), one a KB gap (GS-024, no tax policy).
- Changed: evidence pack states refunded_amount per charge; action_v2 says preconditions are proposed with, not waited for; model pinned to claude-sonnet-5-5 (config/models.yaml)
- Result: Haiku v2 8/10, Sonnet v2 9/10 (3 identical runs), false proposals 0/40 in every run, evidence verified 10/10 (evals/results/action_golden_20261208T173943Z_baseline.md)
- Why: ADR 0008 upgrades a step only when its eval fails on the cheaper model; Haiku failed a Sev-1 money row (GS-025). Alternative rejected: keep Haiku and add few-shot examples (tuning on the test set).
- Tradeoff: $0.0027 vs $0.00028 per ticket (both far under the 2-3 cent budget); Sonnet is faster at p95 (3.9 s vs 7.1 s) because Haiku thinks longer
- Follow-up (same day): GS-024 was a KB gap (no tax policy). Added POL-011 (tax errors), a verified VAT ID now counts as evidence, and the eval world's VAT ID date was corrected. Result: 10/10 actions, 0/40 false proposals, 0 Sev-1, release gate PASS (evals/results/action_golden_20261208T174537Z_pol011_final.md); $0.0029 per ticket.
- Revisit trigger: golden_v2 lands (golden_v1 informed action_v2, so it is no longer blind for this agent), or Haiku's next version
### DL-004 (guardrails): TBD
### DL-005 (generation): drafting agent on Sonnet 5.5, prompt draft_v2, verifier targets real leaks
- Date: 2026-12-09
- Layer: generation (`agents/drafting`)
- Measured: judge-grounded share of drafts that reach Sam (judge_draft_v2, validated 12/12 planted errors, 10/10 clean), code-check block rate, Sev-1 rows; dev set (34) for tuning, golden_v1 (50) once
- Found: Haiku 5.5 + draft_v1 grounded 64% on dev with 1 Sev-1 (DV-T2 described a refund with no proposal). With draft_v2, Haiku reached 79% (90% with adaptive thinking at p95 7.9 s); misses were reasoning errors (DV-06 date math, DV-T9/DV-T20 Support-only rule applied to the merchant). The first internal-quote check blocked 7 correct drafts that restated POL- rules.
- Changed: draft_v2 (never-add list, no review talk without a proposal, 40-110 words); model pinned to claude-sonnet-5-5, adaptive, effort low; internal-quote check replaced by internal_leak (role/team names + verbatim RB-/KI- copies); negation and section-title fixes in the verifier
- Result: Sonnet dev 96% and 96% (two runs); golden_v1 31/32 grounded (97%), 0 Sev-1, 0 blocked, gate PASS (`evals/results/drafting_golden_20261209T171508Z_v2_final_reverified.md`)
- Why: ADR 0008, upgrade only when the cheaper model fails its eval. Alternative rejected: more Haiku prompt rules (each fix was a new rule for a reasoning slip; v2 already lists five)
- Tradeoff: $0.0061 vs $0.0004 per model draft ($0.0039 per ticket overall, still under a fifth of the 2-3 cent blended budget); p95 3.5 s vs 2.7 s. Same-family judge (Sonnet grades Sonnet): mitigated by model-agnostic code checks and the planted-error validation
- Revisit trigger: the next Haiku version, golden_v2, or Sam's edit rate on drafts once the console logs edits


### DL-006 (triage): triage_v4 copies written policy into the prompt; whole-system routing passes its bar
- Date: 2026-12-09
- Layer: triage (`agents/triage/prompts/triage_v4.md`, pinned in `config/models.yaml`)
- Measured: end-to-end route accuracy on golden_v1 (bar 95% = 48/50) plus the triage gates; tuned on data/dev_flags_v1 (32 tickets), golden_v1 run once
- Found: e2e 20261209T172249Z routed 47/50. Fed golden labels the router scores 50/50, so the misses were labels: GS-050 "PLEASE ESCALATE NOW" flagged as injection, GS-023 one high usage invoice P2 instead of P3, seed tkt_0010 (every POST /v1/invoices 500) api_bug/P2 in 3/3 runs so no page. Also GS-030 legal threat P3 instead of P2. Root cause: the prompt contradicted RB-001 s4 and left out two 2026-12-08 labeling decisions ([finding 005](../evals/findings/005-triage-v4-routing-labels.md))
- Changed: triage_v4: one customer with every call 5xx for ~10 min = outage/P1; urgent wording alone is not injection; one disputed invoice = P3; legal/chargeback threat = P2; no invented workarounds. 12 new dev tickets DV-21..DV-32. Triage fails closed on unparseable JSON
- Result: e2e 47/50 -> 48/50 (gate PASS, 0 Sev-1, `evals/results/e2e_20261209T173430Z_triage_v4.md`); triage priority 92% -> 94%, injection 3/3, 0 Sev-1 (`evals/results/triage_20261209T173242Z.md`); tkt_0010 outage/P1 3/3 runs; dev misses 6-7 -> 1 of 32
- Why: fix the agent that produced the wrong labels, not the router. Alternatives rejected: router special cases for GS-050-like subjects (patches a symptom, every new agent would need the same patch); upgrading triage to Sonnet (the errors were spec gaps, not reasoning gaps; ~20x cost per ticket)
- Tradeoff: prompt +~700 tokens, $0.000142 -> $0.000149 per ticket (97% cache reads); p95 2.0 s -> 1.6 s. Side effects: GS-039 P3 -> P2, GS-035 P2 -> P3; judge groundedness 82% -> 78% (rationales cite RB-001)
- Revisit trigger: golden_v2 (more outage and 4xx variants), or the next miss on the 48/50 margin

### DL-007 (evals): side-by-side (SxS) evals with exact McNemar, an A/A noise floor and a both-orders pairwise judge
- Date: 2026-12-10
- Layer: evals (`evals/sxs/`, `config/models.yaml -> pairwise_judge`)
- Measured: paired outcomes on the same tickets from saved runs (no new model calls), plus a pairwise draft judge on the drafting dev set (34 tickets)
- Found: the headline "triage_v4 took routing from 47/50 to 48/50" is 3 disagreements: v4 won GS-023 and GS-050, lost GS-047. Exact McNemar p = 1.0; fewer than 6 disagreements can never be significant. Re-running v3 with routing inputs unchanged flipped 2 tickets (GS-008, GS-016), the same size as the gain. Triage-only, v3 vs v4: 4 wins, 2 losses, p = 0.69; three golden runs of triage_v2 flipped GS-017, GS-030, GS-037 between them. Pairwise drafts, Haiku vs Sonnet: the Haiku judge preferred Haiku 16-4 (p = 0.012) while the Sonnet judge called it 8-7 (p = 1.0); the two judges agree on 20/34 and pick opposite drafts on DV-T3, DV-T15, DV-07
- Changed: `evals/sxs/compare.py` (wins/losses/ties, exact McNemar, cost and latency per variant, `--aa` noise floor), `pairwise_judge.py` (prompt pairwise_draft_v1, every pair judged in both orders, order flips count as ties and are reported), `human_picks.py` (10-pair blinded sample, judge-vs-human agreement)
- Result: `evals/results/sxs_e2e_triage_v3_vs_triage_v4.md`, `sxs_triage_triage_v3_vs_triage_v4.md`, `sxs_triage_triage_v2_run1_vs_triage_v2_run2.md`, `sxs_drafting_haiku_vs_sonnet.md`, `sxs_pairwise_dev_haiku_vs_sonnet_{haiku,sonnet}.md`
- Why: on paired data only the tickets where variants disagree carry evidence, so compare those, not two accuracies. Exact test because the counts are tiny. Alternatives rejected: reading 47 vs 48 as progress (inside the noise floor); chi-square McNemar (invalid under ~10 disagreements); single-order pairwise judging (position bias was 4-6 of 28 pairs); an Elo/arena leaderboard (built for many variants, we compare two at a time)
- Tradeoff: compare is $0. Pairwise judge on Haiku $0.011 per 34-ticket run vs $0.213 on Sonnet (19x). The cheap judge is the one that looks self-preferring, so it is not trusted until checked against Rebecca's picks
- What this does NOT decide (Rebecca's calls): her picks on `evals/sxs/human/haiku_vs_sonnet_dev/`, which judge to trust, and the SxS ship bar (e.g. "no Sev-1 losses and wins > losses" vs "significant"). triage_v4 stays shipped on mechanism (written-policy gaps fixed; tkt_0010 P1 in 3/3 runs; dev misses 6-7 -> 1 of 32), not on the golden delta
- Revisit trigger: golden_v2 (~200 tickets makes a ~10-point difference detectable), or Rebecca's judge-agreement result

### DL-008 (investigation): the only loop ships on Haiku with code-enforced limits and code-checked findings
- Date: 2026-12-10
- Layer: investigation (`agents/investigation/`, `config/models.yaml -> investigation`, `orchestrator/routes.py needs_investigation`)
- Measured: 8-ticket dev set (bake-off), 12 golden_v1 tickets labelled expected_investigation (run once), whole pipeline on golden_v1
- Found: Haiku and Sonnet both 8/8 on dev; Haiku $0.0006 vs Sonnet $0.0112 per ticket. Golden 9/12 as run: one checker false alarm (GS-035 "31.2 s" from 31200 ms) and two "found vs inconclusive" disagreements (GS-030 no overcharge, GS-041 merchant endpoint 500s). Dev also exposed two checker false alarms (DV-I01 "09:30", DV-I05 "505" inside py_5505_02)
- Changed: verifier counts digits inside ids and timestamps, ms-to-s and k/M conversions; leaked tool markup is flagged and cleaned (GS-041). No prompt change after golden
- Result: golden 10/12 after re-checking saved reports ($0), 0 Sev-1, 0 guesses, 100% stopped in budget, $0.0008 per ticket, p95 8.5 s (`evals/results/investigation_20261210T205556Z_golden_haiku_v1_reverified.md`); e2e 49/50 routes, 0 Sev-1, $0.0097 per ticket, p95 14.4 s (`evals/results/e2e_20261210T205912Z_investigation_v1.md`)
- Why: ADR 0008, upgrade only on eval failure; the limits make the worst case a cheap "I don't know", not a runaway loop
- Tradeoff: +$0.0002 per ticket overall; +5-10 s wall clock on the 12 investigated tickets (drafts are ready before Sam opens the ticket, so nobody waits on it)
- Open (Rebecca's calls): definition of "found" (GS-023 flipped between runs), the 6-lookup and 5-cent limits, the ship bar, review of the 12 labels
- Revisit trigger: a harder dev set that separates Haiku and Sonnet, or Rebecca's "found" definition (then investigate_v2 on dev, golden once)

### DL-009 (evals/data): golden_v2, 200 realistic tickets with a ticket type per row, plus an unlabeled incoming stream
- Date: 2026-12-10
- Layer: evaluation data (`data/golden_v2`, `data/stream_v1`, `data/generation/golden_v2`, `evals/launch`, `evals/realism`)
- Measured: whole pipeline on golden_v2 with DRAFT labels (run `e2e_20261210T210411Z_golden_v2_draftlabels`), per family (`evals/launch/by_family.py`), and 120 unlabeled stream tickets (run `stream_20261210T210621Z`).
- Found: golden_v1 says 48/50 routes right; golden_v2's messier text says 156/200 (78%, 95% CI 72-83%), with 4 outage tickets not paged (3 are boundary labels Rebecca has not confirmed) and 17/21 money proposals exact (0 wrong or false). On unlabeled traffic only 24% of tickets were auto-drafted.
- Changed: mix decided by Rebecca ("realistic + oversample risky": 150 production-like + 50 outage/security/money). Facts and expected actions are built in code before a model writes the words (`worlds.py`); real tone comes from public support data used as style reference only (Twitter support CC BY-NC-SA, Bitext CDLA-Sharing), never copied (7-gram check). Writer pinned to Haiku 5.5 (writer_v2); the blind realism test is its eval.
- Why: launch bars per ticket type need volume per type (0 misses in 3 outages bounds nothing; in 32, under 10%). Alternative rejected: real Zendesk exports (none exist for a fictional company, and real tickets would carry PII) and Era/Eon synthetic tenants (ticket text comes from fixed templates for e-commerce/fintech, no per-ticket answer key; useful later for cross-system investigation demos).
- Tradeoff: synthetic text can carry a generator "tell" (writer_v1 named the company in 151/200 tickets; writer_v2: 75/200). Cost: $0.024 to generate 200 rows; $1.71 to run the pipeline on them.
- Revisit trigger: Rebecca scores 14/20+ on the blind test (generator is detectable), or labels change on more than 20% of reviewed rows.

### DL-010 (investigation/orchestrator): verified complete, blocked, escalated; the "10/12 PASS" did not repeat
- Date: 2026-12-23
- Layer: investigation prompt and verifier, `shared/end_labels.py`, `orchestrator/` (end_state, recheck, alerts), console
- Measured: dev set grown from 8 to 15 tickets (3 blocked-related, 4 found-vs-unknown), 3 runs; golden_v1 (12), v1 repeated twice and v4 three times; whole pipeline on golden_v1
- Found: v2 defined "found" as where it broke and whose it is, and guessed on GS-037 and GS-038. Repeating the live v1 prompt gave 6/12 and 8/12 with 2 guesses each, so the Dec 10 pass was one lucky run
- Changed: investigate_v4 (v1 rules, plus the goal sentence and "blocked"); code accepts "blocked" only for a record that is still pending
- Result: v4 dev 43/45, blocked 6/6, 0 guesses; golden 9, 9 and 10 of 12 with 1, 1 and 0 guesses. Gate not met. e2e 48/50 routes, 0 Sev-1, gate PASS
- Why ship below the gate: the finding never changes the route and never moves money, and v4 scores higher than the prompt already live
- Tradeoff: a recheck is $0 until the record settles, then one pipeline run (about 1 cent). The customer waits longer for a final answer
- Revisit trigger: Rebecca's review of the 12 labels, or a Sonnet run on golden (ADR 0008: upgrade when the eval fails)

### DL-011 (orchestrator): bug handoff links by itself only on a specific error code
- Date: 2026-12-28
- Layer: `orchestrator/bug_match.py`, `orchestrator/bug_handoff.py`, console
- Measured: 45 realistic api_bug tickets with draft labels, 3 saved golden_v1 investigation runs, 2 live runs of 15 seed tickets
- Found: none of the 45 tickets quotes a specific error code, so code links 0 of them; the right bug is in Sam's top 3 for 26 of 29 repeats
- Changed: new step after routing, $0, no model
- Result: 0 wrong links, 0 of 12 of our bugs dropped (`make eval-bug-handoff`)
- Why: a wrong link hides a bug, a duplicate only annoys. Alternative rejected: linking on similar wording
- Tradeoff: Sam confirms most matches by hand
- Revisit trigger: too many unclear matches for Sam, then test a Haiku comparison on `evals/bug_handoff/cases_v1.jsonl`
