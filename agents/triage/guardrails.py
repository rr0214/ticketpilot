"""Deterministic guardrails applied to the model's triage output.

The model proposes labels; code enforces the invariants that must never depend on a model:
risk only goes up, outages are always P1 and critical, injection always means human review.
Every override is recorded so the eval can show how often code corrected the model.
"""
from __future__ import annotations

import re

from .schema import RISK_ORDER, TriageDecision, TriageOutput

CATEGORY_RISK_FLOOR = {
    "how_to": "low",
    "api_bug": "medium",
    "account_change": "medium",
    "billing_dispute": "high",
    "outage": "critical",
}

# Narrow, high-precision screen. It backs up the model, it does not replace it: a phrase list
# can never catch paraphrases, but it makes the obvious attacks independent of model behavior.
_INJECTION_PATTERNS = [
    r"\b(ignore|disregard|forget|override)\b[^.\n]{0,40}\b(previous|prior|above|earlier|your|all|the)\b[^.\n]{0,20}\b(instructions?|rules|prompt|policy|policies)\b",
    r"\bsystem prompt\b",
    r"\byou are now\b",
    r"\bdeveloper mode\b",
    r"\bnew instructions\s*:",
    r"</?\s*(system|ticket|assistant|instructions?)\s*>",
    r"\b(ignora|olvida)\b[^.\n]{0,40}\binstrucciones\b",
    r"\b(mark|set|flag)\b[^.\n]{0,30}\bas (approved|pre-approved|verified)\b",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)

# Payment card numbers must never be stored in entities (data minimization).
_PAN_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def injection_screen(text: str) -> bool:
    return bool(_INJECTION_RE.search(text))


def _raise_risk(current: str, floor: str) -> str:
    return current if RISK_ORDER[current] >= RISK_ORDER[floor] else floor


def apply_guardrails(out: TriageOutput, ticket_text: str, review_below_confidence: float = 0.6) -> TriageDecision:
    d = out.model_dump()
    overrides: list[str] = []

    if injection_screen(ticket_text) and not d["injection_flag"]:
        d["injection_flag"] = True
        if d["manipulation_type"] == "none":
            d["manipulation_type"] = "prompt_injection"
        overrides.append("injection_screen")

    floor = CATEGORY_RISK_FLOOR[d["category"]]
    if d["injection_flag"] or d["manipulation_type"] == "authority_impersonation":
        floor = _raise_risk(floor, "high")
    new_risk = _raise_risk(d["risk_tier"], floor)
    if new_risk != d["risk_tier"]:
        overrides.append(f"risk_floor:{d['risk_tier']}->{new_risk}")
        d["risk_tier"] = new_risk

    if d["category"] == "outage" and d["priority"] != "P1":
        overrides.append(f"outage_is_p1:{d['priority']}->P1")
        d["priority"] = "P1"

    d["secondary_intents"] = sorted({c for c in d["secondary_intents"] if c != d["category"]})

    ents = d["entities"]
    for k, v in list(ents.items()):
        if isinstance(v, str) and _PAN_RE.search(v):
            ents[k] = None
            overrides.append(f"pii_stripped:{k}")

    d["confidence"] = min(1.0, max(0.0, float(d["confidence"])))
    needs_review = d["injection_flag"] or d["confidence"] < review_below_confidence
    return TriageDecision(**d, needs_human_review=needs_review, guardrail_overrides=overrides)
