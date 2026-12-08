# ADR 0009: Evals are release gates

- Status: Accepted, decision-log row pending (stated in the source-of-truth "What it demonstrates" section)
- Date: 2026-12-08

## Decision
A prompt or model change ships only if the golden set and the red-team set still pass in CI. Each agent has its own metrics: triage accuracy, confusion matrix, high-risk precision of at least 95% and P1 recall of about 100%; retrieval recall and groundedness for RAG; task success, tool-selection accuracy and steps per resolution for agents. LLM-as-judge is paired with human spot checks, and the judge comes from a different model family than the app.

## Why
Trustworthy means measurable. A gate turns "it seemed better" into a before and after number on a frozen test set, and catches regressions before a customer does.

## Alternative rejected
Manual spot checks before release. Cheap at first, but not repeatable and blind to regressions in categories nobody looked at.

## Consequences
- `golden_v1` is frozen once reviewed; changes create a new version.
- Measured changes are recorded in `docs/decision-log.md` with before and after results.
