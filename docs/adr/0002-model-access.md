# ADR 0002: Model access

Status: Proposed by Claude (principal engineer), awaiting decision from Rebecca and Kiran

## Context
We need to call models for triage, drafts and the judge, and the judge must come from a different model family than the app.

## Options considered
- A. OpenRouter behind our own thin wrapper.
- B. Direct provider APIs, one client per provider.

## Recommendation
A. All model calls go through one wrapper module in our code. Model ids and temperatures live in config/models.yaml. Swapping to direct APIs later means changing one file.

## Consequences and tradeoffs
- One key and one request format makes a cross-family judge a one line config change.
- One extra network hop, so latency must be measured, not assumed.
- Another vendor sees prompts. Acceptable because all data is synthetic. Note in docs/threat-model.md.
- Provider specific features (for example prompt caching) may be limited. Check before relying on them.

## Revisit trigger
If measured latency pushes triage past the 3 second p95 target, or a needed provider feature is unavailable through the gateway.
