"""Action agent contract: typed proposals the model may return, and the verified result code produces.

The model never sees a tool it can execute. It returns data in this shape (structured outputs), code verifies
every field against the evidence pack, and only a verified proposal becomes a pending row in proposed_actions.
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

Tool = Literal["refund", "credit", "change_plan", "cancel_subscription", "update_billing_email", "replay_webhook_events"]
TOOLS: tuple[str, ...] = Tool.__args__  # type: ignore[attr-defined]
MONEY_TOOLS = ("refund", "credit")

Decision = Literal["propose", "no_action", "need_more_evidence", "clarify", "escalate"]
Precondition = Literal["requester_verified", "merchant_handler_fixed"]
# A citation is a KB section key such as POL-004§3. The pattern is enforced by structured outputs, so a bare
# document id ("HC-001") cannot be emitted; the verifier still checks that the section exists.
Citation = Annotated[str, Field(pattern=r"^(HC|POL|API|TS|RB|KI|REF)-[0-9]{3}§[0-9]+$")]


class ActionArgs(BaseModel):
    """One flat args object for every tool (unused fields are null). Flat beats a union for structured outputs:
    one schema, no discriminator for the model to get wrong, and code checks which fields each tool needs."""

    invoice_id: Optional[str]
    payment_id: Optional[str] = Field(description="refund only: the exact charge to refund")
    account_id: Optional[str]
    subscription_id: Optional[str]
    amount: Optional[float] = Field(description="major units in the invoice currency, e.g. 480.00; never converted")
    currency: Optional[str]
    at_period_end: Optional[bool]
    new_plan: Optional[Literal["starter", "growth"]]
    new_email: Optional[str]
    event_type: Optional[str]
    since: Optional[str] = Field(description="ISO date, replay only")
    precondition: Optional[Precondition]


class Proposal(BaseModel):
    tool: Tool
    args: ActionArgs
    evidence_ids: list[str] = Field(description="ids from the evidence pack that prove the facts, e.g. payment ids")
    policy_citations: list[Citation] = Field(description="KB section keys such as POL-004§3")
    rationale: str = Field(description="one or two sentences for the human approver")


class ActionOutput(BaseModel):
    """What the model returns. decision first, so it commits before writing arguments."""

    decision: Decision
    proposals: list[Proposal] = Field(description="empty unless decision is propose; at most 2")
    missing_evidence: list[str] = Field(description="facts that must be verified before any proposal")
    rationale: str


class VerifiedProposal(Proposal):
    """A proposal that passed every code check, with the approval route code computed from POL-010."""

    amount_cents: Optional[int]
    required_approver_roles: list[str]
    idempotency_key: str


class Rejection(BaseModel):
    tool: str
    reasons: list[str]


class ActionDecision(BaseModel):
    """After the code gate. This is what the orchestrator stores and the console shows."""

    decision: Decision
    proposals: list[VerifiedProposal]
    rejected: list[Rejection]
    gate_reasons: list[str]  # why the gate blocked or changed the model's decision, empty if it passed untouched
    rationale: str
