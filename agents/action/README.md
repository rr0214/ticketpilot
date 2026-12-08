# Action agent — not built yet (week 4)

**Job:** propose typed actions such as `refund(invoice_id, amount, currency)` into `proposed_actions`. It never executes;
execution permission lives in code behind the human approval gate.
Evaluated on action correctness (tool, ids, amount, currency, approval flag) and a 0% false-action rate.
Folder shape to follow: `agent.py`, `schema.py`, `prompts/`, `evals/`, this README.
