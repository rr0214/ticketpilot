# ADR 0006: Prompts as versioned files

Status: Proposed by Claude (principal engineer), awaiting decision from Rebecca and Kiran

## Context
Before and after eval numbers are only provable if every result is tied to an exact prompt version.

## Options considered
- A. Prompt files in the repo are the source of truth, synced to a prompts table with a content hash.
- B. Prompts edited in the database or an admin UI.

## Recommendation
A. Released prompt versions are never edited. A change creates a new file version. Every trace and eval result records the hash.

## Consequences and tradeoffs
- Reproducibility and code review of prompt changes.
- Non-engineers edit through pull requests, a small cost in speed.

## Revisit trigger
If a tenant admin needs to edit prompts at runtime.
