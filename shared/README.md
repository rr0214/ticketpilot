# Shared plumbing

Nothing agent-specific lives here.

- `llm.py`: model pins from `config/models.yaml`, the Claude client, token usage and cost math.
- `db.py`: Postgres connection.
- `audit.py`: the one function every agent uses to write its `audit_log` row (the durable record).
- `tracing.py`: OpenTelemetry. One trace per ticket, one span per agent step, one GenAI span per model call. The exporter is chosen by config (Langfuse Cloud, any OTLP backend, console, or off), so switching viewers is an env change, not a code change.
