# Shared plumbing

Nothing agent-specific lives here.

- `llm.py`: model pins from `config/models.yaml`, the Claude client, token usage and cost math.
- `gateway.py`: the one front door for every agent's model call: backup model, circuit breaker, cost at the answering model's price (ADR 0015).
- `gateway_report.py`: cost, latency and backup use per agent and model, read from `pipeline_runs` (`make gateway-report`, $0).
- `db.py`: Postgres connection.
- `audit.py`: the one function every agent uses to write its `audit_log` row (the durable record).
- `tracing.py`: OpenTelemetry. One trace per ticket, one span per agent step, one GenAI span per model call. The exporter is chosen by config (Langfuse Cloud, any OTLP backend, console, or off), so switching viewers is an env change, not a code change.
