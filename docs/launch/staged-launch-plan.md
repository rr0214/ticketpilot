# Staged launch plan: shadow -> assisted -> partial autonomy

**Status: DRAFT for Rebecca.** Gates are filled in from her per-family bars (`launch-targets-options.md`).
Locked architecture is unchanged at every stage: agents propose, only humans approve money; only the
investigation agent loops.

Autonomy is granted **per action**, not per ticket type (Rebecca, 2026-12-30): replies to how-to questions can be in
stage 3 while refunds stay in stage 2. Test results and bars are still tracked per family, so a weak spot such as
outages stays visible. Levels per action: [How much the AI is allowed to do](../autonomy.md).

| Stage | What the AI does | What Sam sees | Go gate to enter (per family) | Leave / roll back if |
|---|---|---|---|---|
| **0. Offline** | Runs on golden_v2 only | Nothing | Family bar met on golden_v2 with confirmed labels; 0 Sev-1; judges for that family validated (docs/launch/judge-inventory.md) | n/a |
| **1. Shadow** (2 weeks or 300 tickets per family, whichever is later) | Runs on every live ticket; output stored, never shown | Nothing; Sam works as today | Stage 0 passed | Any Sev-1 in shadow: fix, re-run golden_v2, restart the shadow clock |
| **2. Assisted** | Route, draft and proposals shown as suggestions | Suggested queue, draft, Approve/Decline; nothing sends without Sam | Shadow: agreement with Sam's actual decisions ≥ the family bar; 0 Sev-1; online metrics stable (stream report: to-human share, flag rate, cost, p95) | Sam's edit/override rate on a family rises above 30% for a week; any Sev-1 -> back to shadow |
| **3. Partial autonomy** (one action at a time) | First action: auto-sends replies to how-to questions (grounded, confidence ≥ threshold, not flagged); everything else stays assisted | Auto-sent replies in a review log; 10% random QA sample | 4 weeks in assisted with draft acceptance ≥ 85% unedited and grounded ≥ 95%; CSAT on AI-drafted replies not below human baseline | Any grounded-check failure that reached a customer, or CSAT drops 5+ points: back to assisted |
| **Never autonomous** | Moving money, changing an account, answering an outage or security ticket | Always a human decision | Locked architecture (ADR 0004) | n/a |

**Kill switch:** one config flag per family drops it back to stage 1 instantly (route everything to Sam). Every
stage change is a row in the SoT decision log with the numbers that justified it.

**Online metrics we watch in stages 1 to 3** (no labels needed, from `python -m orchestrator.stream` style reports):
to-human share, page count, flag rate, "I don't know" rate, triage confidence below 0.6, failed steps, cost per
ticket, p95. A sudden shift in any of them triggers trace review before the next stage.
