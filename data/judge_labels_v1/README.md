# judge_labels_v1: hand labels for the rationale-groundedness judge

20 triage rationales, each labeled grounded (true) or not (false): 10 grounded, 10 not. 15 are real model
outputs from the 2026-12-08 runs (including the four "requester verified" rationales on GS-044 and GS-047);
5 are synthetic, each with one planted error (wrong invoice id, wrong amount, invented plan, invented scope,
invented history), so the judge is tested on subtle misses too, not only the one pattern we already know.

Status: drafted by Claude on 2026-12-08, **pending Rebecca's review**. The judge stays a tracked metric, not
a release gate, until these labels are reviewed. Excluded on purpose: GS-050 ("claimed P1 outage is
unsupported"), which is a borderline paraphrase two reasonable labelers could split on.

Run: `python3 -m agents.triage.evals.validate_judge` reports TPR (catches ungrounded rationales) and TNR
(passes grounded ones), with the cost of the run.
