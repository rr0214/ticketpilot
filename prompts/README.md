# Prompts

Each agent keeps its own prompts in `agents/<agent>/prompts/` (for example `agents/triage/prompts/triage_v1.md`).
The drafting prompts and the draft judge now live in `agents/drafting/prompts/` (the old placeholders here were removed).

Prompts are versioned files and this repo is the source of truth. Every result row stores `<version>@<sha256 prefix>` of the exact text.
Never edit a released version; add a new one (`triage_v2.md`) and re-run the eval.
