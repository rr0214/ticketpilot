"""How closely should Sam look at this ticket? One label, one plain reason. No model call, so it costs $0.

Two labels: "Quick check" and "Check closely". A person reviews every ticket either way; the label only says how much
attention it needs. It FAILS TOWARD CLOSE: "Quick check" has to be earned by passing every rule below, so a missing
result, an unknown category or a new risk tier can never come out as "Quick check".

Why not show the model's confidence number: people see "90%" and stop reading, and the number is weak evidence here.
In 762 saved triage results it never went below 0.60, and all 3 golden_v1 misses in run 20261209T173242Z (GS-029,
GS-035, GS-039) scored 0.80 or 0.85. So confidence can only add caution, never remove it. The rules that carry the
label are facts: money, account changes, scam flags, and whether the help docs answered the question.
"""
from __future__ import annotations

from typing import Any, NamedTuple, Optional

# Below this the AI "wasn't sure". Higher than triage's own 0.60 human-review cutoff, which no saved run ever crossed.
UNSURE_BELOW = 0.80


class Label(NamedTuple):
    quick: bool
    reason: str
    tone: str  # green | amber | red

    @property
    def title(self) -> str:
        return "Quick check" if self.quick else "Check closely"


def _close(reason: str, tone: str = "amber") -> Label:
    return Label(False, reason, tone)


def label(triage: Optional[dict[str, Any]], knowledge_outcome: Optional[str], action_statuses: tuple[str, ...] = (),
          draft_blocked: bool = False, failed_step: Optional[str] = None) -> Optional[Label]:
    """None = nothing for Sam to check (not read by the AI yet, or a person already decided the action).
    Rule order picks which reason Sam sees when several apply: the costliest mistake first."""
    if not triage:
        return None
    if triage["injection_flag"] or triage["social_engineering_flag"]:
        return _close("possible scam", "red")
    if triage["category"] == "outage" or triage["priority"] == "P1":
        return _close("this may be an outage", "red")
    if "failed" in action_statuses:
        return _close("the approved action did not go through", "red")
    if action_statuses and "pending" not in action_statuses:
        return None
    if failed_step:
        return _close("an AI step failed on this ticket")
    if triage["category"] == "billing_dispute":
        return _close("money is involved")
    if "pending" in action_statuses or triage["category"] == "account_change":
        return _close("this could change the customer's account")
    if draft_blocked:
        return _close("the draft reply failed a safety check")
    if triage["confidence"] is None or float(triage["confidence"]) < UNSURE_BELOW:
        return _close("the AI wasn't sure what this is about")
    if triage["category"] == "api_bug":
        return _close("this may be a bug on our side")
    if knowledge_outcome == "dont_know":
        return _close("the help docs don't answer this")
    if knowledge_outcome == "partial_handoff":
        return _close("the help docs only answer part of this")
    if triage["category"] != "how_to" or triage["risk_tier"] != "low" or triage.get("needs_human_review") \
            or knowledge_outcome != "answer":
        return _close("this one doesn't fit the simple cases")
    return Label(True, "low risk, and the help docs answer it", "green")


def for_ticket(t: dict[str, Any]) -> Optional[Label]:
    """The label for a ticket as console/data.py loads it."""
    return label(t["triage"], (t["knowledge"] or {}).get("outcome"), tuple(a["status"] for a in t["actions"]),
                 bool((t["draft"] or {}).get("blocked")), (t["pipeline"] or {}).get("failed_step"))
