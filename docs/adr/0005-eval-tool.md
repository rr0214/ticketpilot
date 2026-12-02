# ADR 0005: Eval tool

Status: Proposed by Claude (principal engineer). Rebecca approved the two tool approach on 2026-12-02. Awaiting Kiran.

## Context
We need repeatable evals that run in CI, compare prompt versions, support code checks plus LLM judges, and check which tools the agent called.

## Options considered
- A. Promptfoo as the CI gate, Phoenix for exploring failures.
- B. Phoenix only (tracing, evals, datasets and experiments in one tool).
- C. Braintrust (hosted).
- D. Custom scripts only.

## Recommendation
A. Promptfoo config in the repo runs the golden set on every change, with code assertions and custom Python checks for P1 recall, schema validity, PII and language. Tool checks use Promptfoo trace assertions fed by our OpenTelemetry spans. Judge prompts are versioned files. Results are saved to evals/results/. Error analysis (reading traces and writing first failure notes) happens in Phoenix.

## Consequences and tradeoffs
- Clear split: Phoenix to explore and learn, Promptfoo to gate releases.
- Two tools to learn and run, with some overlap in eval features. Keep the boundary: no gating logic in Phoenix, no trace browsing in Promptfoo.
- Promptfoo trace assertions are newer. Kiran should confirm they work with our spans before we depend on them. Fallback: assert on tool calls recorded in our own audit log.
- Judge validation (true positive and true negative rate) needs our own small script.

## Revisit trigger
If maintaining two tools costs more time than it saves, consolidate on Phoenix only.
