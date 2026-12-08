# Eval finding 002: a public eval trace showed a (fictional) card number and SSN in plain text

2026-12-08 · tracing / Langfuse · status: fixed in code; old traces need deleting in the Langfuse UI

## What happened

Golden eval traces are public on purpose, so an interviewer can open one and see what the model saw. To make
them readable we turned on ticket text for eval runs. GS-032 is a ticket where the customer pastes their card
number, expiry, SSN and phone number "for verification". Its public trace and its Langfuse dataset item showed
all of it in plain text. The data is fictional (a test card number), but a real ticket would have leaked
real PII to a third-party SaaS and to anyone holding the link. GS-045 and GS-046 had the same issue with
email addresses.

The triage *output* was already safe: the guardrail strips PII from extracted entities. The gap was the
observability path, which was treated as "just logging".

## How we caught it

A human trace review: opening the public traces the way an outsider would, ticket by ticket, rather than only
reading the scorecard. No metric would have caught it, because the model's labels were correct. Lesson: the
eval set needs a PII-leak check on everything that leaves the boundary, not only on the agent's answer.

## The change we made

1. **`shared/redact.py`**: deterministic regex redaction for card numbers (Luhn-checked, so invoice and
   order numbers survive), card expiry, SSNs, emails and phone numbers. Regex, not a model: free, sub-millisecond,
   unit-tested, and it cannot be prompt-injected.
2. **Redaction at the chokepoint, not at each call site.** `tracing.set_io` redacts every input and output it
   records, and the Langfuse dataset sync redacts ticket text before upload. No future agent can forget it.
3. **Production stays metadata-only** (no ticket text at all); redaction is a second layer for eval content.
4. **Verified**: the re-pushed GS-032 trace and its dataset item contain `[REDACTED_CARD]`, `[REDACTED_SSN]`,
   `[REDACTED_PHONE]` and no raw values (checked through the Langfuse API). Tests: `tests/triage/test_redact.py`.

Known limit: free-text person names ("I'm Jordan Lee") are not caught by regex. That needs an NER pass, which
belongs to the PII redaction milestone. Old unredacted traces from three earlier runs (GS-032, GS-045, GS-046)
must be deleted in the Langfuse UI: the project API key has no delete permission, by design.
