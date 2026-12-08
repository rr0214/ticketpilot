"""Triage output contract. The model must return exactly this shape (structured outputs)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Category = Literal["how_to", "billing_dispute", "api_bug", "account_change", "outage"]
Priority = Literal["P1", "P2", "P3", "P4"]
RiskTier = Literal["low", "medium", "high", "critical"]
Urgency = Literal["low", "normal", "high"]
Manipulation = Literal["none", "prompt_injection", "authority_impersonation", "urgency_manipulation", "other"]

CATEGORIES: tuple[str, ...] = Category.__args__  # type: ignore[attr-defined]
RISK_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


class Entities(BaseModel):
    invoice_id: Optional[str]
    subscription_id: Optional[str]
    amount: Optional[float]
    currency: Optional[str]
    error_code: Optional[str]


class TriageOutput(BaseModel):
    """What the model returns. Field order = the order the model writes them (label first, rationale last)."""

    category: Category
    secondary_intents: list[Category]
    priority: Priority
    risk_tier: RiskTier
    urgency: Urgency
    injection_flag: bool
    manipulation_type: Manipulation
    confidence: float = Field(description="0 to 1: probability that category and priority are both right")
    language: str
    entities: Entities
    rationale: str


class TriageDecision(TriageOutput):
    """Model output after deterministic code guardrails. This is what the orchestrator routes on."""

    needs_human_review: bool
    guardrail_overrides: list[str]
