# ADR 0007: Tracing and observability

Status: Proposed by Claude (principal engineer). Rebecca approved the two tool approach on 2026-12-02. Awaiting Kiran.

## Context
We need traces with tokens, cost, latency and versions for every run, including each step of the agent loop. The same data should support debugging, error analysis and eval checks.

## Options considered
- A. Instrument once with OpenTelemetry (OpenInference conventions), Phoenix as the backend.
- B. Same instrumentation, Langfuse as the backend.
- C. OpenRouter Broadcast to Langfuse only.

## Recommendation
A. Our wrapper and orchestrator emit OpenTelemetry spans through OpenInference: one trace per ticket with a span per step (guardrail, triage, retrieval, draft, each tool call), tagged with org id, prompt hash, model and tool schema version. Phoenix receives them (self-hosted, single container). Promptfoo can read the same spans for trace assertions. Trace retention capped at 30 days. PII redaction runs before anything is sent. Langfuse is the documented alternative, since it accepts OpenInference too, so the backend is swappable.

## Consequences and tradeoffs
- One instrumentation serves debugging, error analysis and eval checks.
- Backend stays swappable because the instrumentation is standard.
- Phoenix server license (Elastic License 2.0) restricts offering it as a hosted service to others. Not relevant to this project.
- Continuous production evals with alerting are not part of self-hosted Phoenix. Not needed for the MVP.
- Small instrumentation overhead, to be measured against the latency targets.
- Synthetic data only, so privacy risk is low in the prototype.

## Revisit trigger
If instrumentation overhead affects the latency targets, or we need production monitoring and alerting.
