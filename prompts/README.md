# Prompts

Each agent keeps its own prompts in `agents/<agent>/prompts/` (for example `agents/triage/prompts/triage_v1.md`).
The files that remain here (`draft_v1.md`, `judge_policy_faithful_v1.md`) move into their agent folders when those agents are built.

Prompts are versioned files and this repo is the source of truth. Every result row stores `<version>@<sha256 prefix>` of the exact text.
Never edit a released version; add a new one (`triage_v2.md`) and re-run the eval.
