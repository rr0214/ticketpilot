# Investigation agent — not built yet (week 5)

**Job:** the only agent that loops. Uses read-only tools (payments, webhook_events, logs) within a step budget to find a root cause,
for example use case 9 (webhooks stopped after the switch to annual billing).
Evaluated on task success and steps per resolution (pass within 8 steps on GS-033).
Folder shape to follow: `agent.py`, `tools.py`, `schema.py`, `prompts/`, `evals/`, this README.
