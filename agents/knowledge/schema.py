"""Knowledge agent contracts: what the reranker model must return, and what the agent hands to drafting."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Answerability = Literal["full", "partial", "none"]
Outcome = Literal["answer", "partial_handoff", "dont_know"]


class ChunkJudgment(BaseModel):
    ref: str = Field(description="The candidate's ref, e.g. C3")
    relevance: int = Field(description="0 unrelated, 1 same topic but does not help, 2 needed supporting policy or step, 3 directly answers")


class RerankOutput(BaseModel):
    """Listwise judgment (only the useful candidates are listed, to keep output tokens and latency low), then one
    ticket-level call: does the KB answer this?"""

    judgments: list[ChunkJudgment] = Field(description="Only candidates scored 2 or 3, most relevant first")
    answerability: Answerability
    missing: str = Field(description="What the ticket needs that no passage covers; empty if nothing is missing")


class CitedChunk(BaseModel):
    citation_key: str            # POL-004§2: what drafting cites and a reviewer checks
    doc_key: str
    section_title: str
    content: str
    audience: Literal["customer", "internal"]   # internal = may guide a draft, must not be quoted to a merchant
    relevance: Optional[int] = None             # reranker 0-3 (None when the reranker was skipped)
    keyword_rank: Optional[int] = None
    vector_rank: Optional[int] = None
    rrf_score: float = 0.0


class KnowledgeAnswer(BaseModel):
    """What the orchestrator gets. outcome drives routing: answer -> draft from chunks; partial_handoff -> draft
    what is covered and hand the rest to a human; dont_know -> no draft, escalate with `missing`."""

    outcome: Outcome
    chunks: list[CitedChunk]
    missing: str = ""
    reason: str = ""             # why it abstained: reranker_none, below_threshold, reranker_error, no_candidates
