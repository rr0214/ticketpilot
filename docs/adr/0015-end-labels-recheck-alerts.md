# ADR 0015: Every ticket ends in one of three labels, decided by code; blocked tickets are rechecked for $0

- Status: Proposed (Rebecca approved the goal sentence, the three labels, timestamped evidence and deadline alerts on 2026-12-23; the limits below are defaults for her to confirm)
- Date: 2026-12-23
- Builds on: ADR 0011 (orchestrator), ADR 0013 (investigation agent), ADR 0014 (executor)

## Decision
1. **Goal of the investigation agent (Rebecca's words):** "For a billing dispute or API ticket that needs more evidence, find where the records show it broke and who must fix it, within the set limits. Otherwise hand off what was checked and the open question. Never recommend a refund."
2. **Three end labels** (`shared/end_labels.py`): *verified complete* (nobody acts next, and code checked it), *blocked* (waiting on one named pending record), *escalated* (a named owner acts next). Code decides, not the model. The model can only claim "blocked", and `verifier.py` accepts it only if that record was looked up in this run and its status is still pending.
3. **The ticket's label is computed on every read** (`orchestrator/end_state.py`), never stored. A found cause or a drafted reply does not complete a ticket: engineering still has to fix it, Sam still has to send it. Only a refund the ledger confirms, or a ticket marked resolved, is complete.
4. **Recheck** (`orchestrator/recheck.py`): read the one row the ticket waits on. Still pending: do nothing, $0. Settled: run the whole pipeline once more, because a charge that has now succeeded can be a real duplicate. Past the deadline: escalate to Billing or Engineering. The console enforces the deadline too, so a dead scheduler cannot hide a ticket.
5. **Timestamped evidence:** every lookup is stored on the ticket with its source system, the time it was read and what it said (redacted, 1,500 characters).
6. **Deadline alerts** (`orchestrator/alerts.py`): the owner gets what is known, what is open, the deadline and the step asked for, once when 25% of the reply window is left and once when it is overdue.
7. **A sender with an unsettled payment triggers the loop** even when the action agent says "no action" (it did on tkt_0012). No golden ticket has one, so routes are unaffected.

## Proposed defaults (Rebecca to confirm)
Run `make watch` every 15 minutes. Give up after 7 days for a payment (ACH settles in 3 to 5 business days, HC-010 section 3) and 24 hours for a webhook (the 5 attempts end after about 8 hours, API-005 section 3). At most 3 runs per ticket. Alerts appear in the console and audit trail; no email or Slack.

## Measured
- **tkt_0012, live:** blocked on py_000195 ($0.0010). First recheck: still pending, no model call. After the payment settled: one rerun. Next recheck: nothing to do.
- **Dev set, 15 tickets, 3 runs:** 43/45 right, 6/6 blocked tickets named the right record, 0 false "blocked", 0 guesses.
- **golden_v1, 12 tickets:** the gate does NOT pass reliably, and the old prompt did not either. The table counts every run.

| Prompt | Right, per run | Guesses, per run |
|---|---|---|
| v1 (live since Dec 10) | 10, 6, 8 of 12 | 0, 2, 2 |
| v2 | 8 | 2 |
| v3 | 8 | 1 |
| **v4 (pinned)** | 9, 9, 10 | 1, 1, 0 |

The Dec 10 "10/12, PASS" was one lucky run. The two v1 repeats used today's tool schema, so they are close to, not identical with, the Dec 10 setup. v4 is the best of the four but was chosen after seeing golden results, so golden is no longer a blind test for this agent.
- **Whole pipeline:** 48/50 routes, 0 Sev-1, gate PASS (`evals/results/e2e_*labels_v4*`, drafting stubbed).

## Known failures
- **GS-037:** the agent blames the merchant for signature failures that began with the ledgerly-node 5.0 upgrade. That SDK is ours, so Engineering should look first. This is the guess that keeps the gate red.
- **GS-030, GS-041:** labelled "found", but the agent says "I don't know" in every v4 run. Under the goal sentence both should be found.

## Alternatives rejected
- **Let the model choose the label:** it could call a failed payment "blocked" and wait forever.
- **Re-ask the model on a timer:** same records, same answer; hourly for 7 days is 168 calls that teach nothing.
- **Store the label on the ticket:** it goes stale the moment Sam approves something.
- **Downgrade causes that contain "likely":** on saved runs it caught 1 bad guess and rejected at least 5 correct answers.

## Not built
- Nothing marks a reply as sent, so a completed refund counts as complete even if Sam has not written back, and alerts do not stop when Sam replies outside the console.
- No scheduler is configured, and the hosted demo has none. Its labels and alerts are still computed live on the demo clock.
- Stop on unknown sender, and re-reading the ledger after a refund: next piece of work.
