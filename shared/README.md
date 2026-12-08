# Shared plumbing

Nothing agent-specific lives here. `llm.py`: model pins from `config/models.yaml`, the Claude client, token usage and cost math.
`db.py`: Postgres connection. `audit.py`: the one function every agent uses to write its `audit_log` row.
