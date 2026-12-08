# ADR 0008: Right-size the model per agent

- Status: Accepted, decision-log row pending (stated in the source-of-truth Architecture and Cost sections)
- Date: 2026-12-08

## Decision
Each agent uses the cheapest model that passes its eval: a Haiku-class model for triage (structured JSON output), a Sonnet-class model for drafting. The system prompt and policy docs are prompt-cached. Exact model ids live in config, not code.

## Why
Volume hits the cheap model first. Triage runs on every ticket and needs about 300 ms; drafting runs on fewer tickets and needs better writing. Planning estimate: about 2 to 3 cents blended per ticket, versus $5 to $15 for a human touch. Prompt caching cuts repeated input cost by about 90%.

## Alternative rejected
One frontier model for every step: simpler, but several times the cost and latency on the highest-volume step.

## Revisit trigger
Replace the estimates with measured numbers from `audit_log` once the build runs. Upgrade a step's model only when its eval fails on the cheaper one.
