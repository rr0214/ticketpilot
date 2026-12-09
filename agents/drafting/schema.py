"""Drafting agent contracts: what the orchestrator sends in, what the model returns, what Sam reviews.

DraftRequest and Draft are the interface agreed with the orchestrator (2026-12-09). Fields after the agreed
ones are additive. The model returns DraftOutput (structured outputs); code turns it into a Draft after the
verifier has checked every sentence.
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

from agents.knowledge.schema import CitedChunk

Mode = Literal["answer", "partial", "holding", "clarify"]
ModelMode = Literal["answer", "partial", "clarify"]   # "holding" is written by code, never by the model
Route = Literal["auto_draft", "human_approval", "engineering_handoff", "page_oncall", "escalate_human",
                "human_review", "clarify", "sales_handoff", "security_review"]
# Same pattern the action agent enforces: a bare document id ("HC-001") cannot be emitted.
Citation = Annotated[str, Field(pattern=r"^(HC|POL|API|TS|RB|KI|REF)-[0-9]{3}§[0-9]+$")]


class DraftRequest(BaseModel):
    """Everything drafting may use. Built by the orchestrator from the triage, knowledge and action steps."""

    ticket_id: Optional[str] = None
    subject: str
    body: str
    language: str = "en"
    category: str
    priority: str
    risk_tier: str
    secondary_intents: list[str] = Field(default_factory=list)
    route: str = "auto_draft"
    knowledge_outcome: Literal["answer", "partial_handoff", "dont_know"]
    chunks: list[CitedChunk] = Field(default_factory=list)          # at most 5, from the knowledge agent
    knowledge_missing: str = ""
    action_decision: Optional[Literal["propose", "no_action", "need_more_evidence", "clarify", "escalate"]] = None
    proposals: list[dict] = Field(default_factory=list)             # verified, always PENDING a human approval
    # additive (not in the first contract)
    requester_role: Optional[str] = None
    missing_evidence: list[str] = Field(default_factory=list)       # what the action agent could not verify
    injection_flag: bool = False                                    # backstop: the orchestrator never calls us on these
    social_engineering_flag: bool = False


class Sentence(BaseModel):
    text: str
    citations: list[Citation] = Field(
        description="KB keys that support this sentence. Empty only for greetings, sign-offs, restating the "
                    "customer's question, or describing the pending review")
    new_paragraph: bool = Field(description="true if this sentence starts a new paragraph")


class DraftOutput(BaseModel):
    """What the model returns. mode first, so it commits to answer / partial / clarify before writing."""

    mode: ModelMode
    sentences: list[Sentence]
    human_note: str = Field(description="One line for the support agent: what the draft does not cover or what "
                                        "they must do before sending. Empty if nothing.")


class Draft(BaseModel):
    """What Sam reviews and the orchestrator stores. body is the customer-facing text, with no citation keys."""

    mode: Mode
    body: str
    citations: list[str]                 # every key cited, in order of first use; each is in the request's chunks
    language: str
    # additive
    sentences: list[Sentence] = Field(default_factory=list)
    needs_human: bool = True             # v1 policy: never auto-send; Sam reviews every draft
    human_note: str = ""
    checks_failed: list[str] = Field(default_factory=list)
