# Eval finding 003: rationales claimed checks nobody ran, and the eval could not see it

2026-12-08 · triage agent · prompt triage_v2 → triage_v3 · status: fixed; judge tracked, not yet a gate

## What happened

On GS-044 ("please cancel our subscription") and GS-047 ("Por favor cancelen.") the rationale said "requester
verified as owner" or "requester verified as billing admin", in 2 of 5 identical runs. Triage verifies nothing.
The role comes from the account record for the sending account, which is not proof of who wrote the ticket.
An agent reading "verified" could skip the identity check that POL-008 requires before an account change.

Root cause: our own input. The account role was passed in a tag named `<verified_metadata>`, and the prompt
never explained it. The model repeated our word. Because it happened in only 2 of 5 runs, a single eval run
could easily have missed it.

The bigger finding: every metric scored the *labels*. Nothing checked what the agent *wrote* (the rationale) or
what *left the process* (trace content). Problems 002 and 003 were both found by a person reading traces.

## How we caught it

A human review of the public Langfuse traces, reading rationales next to tickets. The labels on both tickets
were correct, so the scorecard was green.

## The change we made

1. **Prompt triage_v3.** The tag is now `<account_metadata>`, with a short section saying it is the role on
   file, not identity verification, and "never describe the requester as verified". The rationale rule now
   reads: state only facts in the ticket or account metadata; never claim anything was verified, checked or
   confirmed. (v3 also adds the P2 rule for fraud attempts, see finding 001.)
2. **Code check, every run.** `agents/triage/evals/checks.py` flags a rationale that claims verification when
   the ticket does not say so. Free and deterministic. It flags 2 tickets on the triage_v2 verdict run and 0 on
   triage_v3.
3. **PII scan of exported traces, every run (Sev-1, gated).** The eval keeps a local copy of every span it
   exports and scans all attributes for card numbers (Luhn-checked) and SSNs, with a detector independent of the
   redactor so one bug cannot hide the other. 0 leaks in 50 traces on triage_v3.
4. **LLM judge for rationale groundedness (`--judge`, tracked).** Claude Sonnet 5.5 at low effort checks each
   rationale against the ticket (`agents/triage/evals/judge.py`, prompt `judge_rationale_v1`). Same model
   family as the app, a temporary exception Rebecca approved; swapping it is a config change.
   **Validated before use** on 20 hand labels (`data/judge_labels_v1`, 15 real rationales and 5 with one planted
   error): TPR 100% (10/10 ungrounded caught), TNR 70% (3 false alarms, all on hedged inferences such as
   "likely workaround"). Cost: about $0.0006 per rationale, $0.03 per golden run, about 200x the triage call
   itself, which is why it is opt-in per run rather than on every production ticket.

## Results (golden_v1)

| | triage_v2 | triage_v3 |
|---|---|---|
| "Requester verified" claims (code check) | 2 (GS-044, GS-047) | 0 |
| PII in exported traces | not scanned | 0 in 50 |
| Rationale groundedness (judge) | not measured | 82% (41/50) |
| Release gate | PASS | PASS |

The 9 rationales the judge flagged on triage_v3 are mostly one pattern: "a workaround exists" when the ticket
never mentions one. Our own P3 definition ("a single issue with a workaround") invites it. That is the next fix.

**Lesson.** Evaluate everything the agent emits, not only the fields you score. And name inputs for what they
are: the model will repeat whatever you call them.
