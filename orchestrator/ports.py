"""Adapters for agents the orchestrator can run with or without: drafting and investigation.

The orchestrator only depends on the shapes below. When agents/drafting/agent.py lands, load_drafter() returns the
real DraftingAgent with no orchestrator change; until then a no-LLM stub stands in so the pipeline, the audit trail
and the end-to-end eval run today. The stub is labelled "stub" everywhere (model, audit row, eval report) so its
zero cost is never mistaken for a measured drafting cost.

Contract agreed with the drafting thread (2026-12-09):
    DraftingAgent().draft(DraftRequest) -> DraftResult(draft, model, prompt_version, prompt_sha, latency_ms, usage,
                                                       cost_usd, error, trace_id, model_called, blocked)
    blocked=True means the drafting agent's own code verifier rejected its draft: treated like an error (a person writes it).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from shared import tracing
from shared.llm import Usage


# ------------------------------------------------------------------------------------------------ drafting
def draft_request(**fields: Any) -> Any:
    """Build the drafting agent's DraftRequest if it exists, else a plain dict with the same fields."""
    try:
        from agents.drafting.schema import DraftRequest  # type: ignore
    except ImportError:
        return dict(fields)
    return DraftRequest(**fields)


@dataclass
class StubDraft:
    mode: str
    body: str
    citations: list[str]
    language: str

    def model_dump(self) -> dict:
        return {"mode": self.mode, "body": self.body, "citations": self.citations, "language": self.language,
                "stub": True}


@dataclass
class StubDraftResult:
    draft: Optional[StubDraft]
    model: str = "stub"
    prompt_version: str = "stub"
    prompt_sha: str = "none"
    latency_ms: int = 0
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0
    error: Optional[str] = None
    trace_id: Optional[str] = None
    model_called: bool = False
    blocked: bool = False


class StubDrafter:
    """No model. Writes a placeholder that names the sections a real draft must cite, so a reviewer sees the
    hand-off is wired. Never quotes internal sections and never mentions an amount (nothing is promised)."""

    name = "stub"

    def draft(self, req: Any) -> StubDraftResult:
        r = req if isinstance(req, dict) else req.model_dump()
        with tracing.agent_span("drafting", "stub", "stub") as span:
            chunks = [c if isinstance(c, dict) else c.model_dump() for c in r["chunks"]]
            cites = [c["citation_key"] for c in chunks if c.get("audience") == "customer"]
            if r["route"] == "clarify":
                mode, text = "clarify", "[stub] One clarifying question for the customer goes here."
            elif r["knowledge_outcome"] == "dont_know":
                mode, text = "holding", "[stub] Holding reply: a specialist is looking into this."
            else:
                mode = "partial" if r["knowledge_outcome"] == "partial_handoff" else "answer"
                text = "[stub] Reply grounded in: " + (", ".join(cites) or "internal policy only") + "."
            if r.get("proposals"):
                text += " Any refund or change is pending a person's approval."
            span.set_attribute("ticketpilot.drafting.stub", True)
            return StubDraftResult(StubDraft(mode, text, cites, r.get("language") or "en"),
                                   trace_id=tracing.trace_id(span))


def load_drafter(prefer: str = "auto") -> Any:
    """auto: the real drafting agent if it is importable, else the stub. 'stub' forces the stub (free eval runs)."""
    if prefer != "stub":
        try:
            from agents.drafting.agent import DraftingAgent  # type: ignore
            return DraftingAgent()
        except ImportError:
            if prefer == "real":
                raise
    return StubDrafter()


# ------------------------------------------------------------------------------------------- investigation
@dataclass
class InvestigationResult:
    status: str                                   # not_built | found | inconclusive | budget_exhausted | error
    root_cause: Optional[str] = None
    evidence_ids: list[str] = field(default_factory=list)
    steps_used: int = 0
    model: Optional[str] = None
    latency_ms: int = 0
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0
    error: Optional[str] = None


class InvestigationHook:
    """Placeholder for the only agent that loops (read-only tools, step budget). The orchestrator already calls it
    on api_bug tickets, records the step, and routes the same way it will once the agent exists. Today it returns
    not_built and costs nothing; the real agent replaces this class behind the same investigate() signature."""

    name = "not_built"

    def investigate(self, ticket_id: str, subject: str, body: str, category: str) -> InvestigationResult:
        with tracing.step_span("agent.investigation", "agent", status="not_built"):
            return InvestigationResult(status="not_built")


def load_investigator(prefer: str = "auto", conn_factory=None) -> Any:
    """auto: the real investigation agent when it is importable AND a database is available (its tools read
    Ledgerly's logs), else the no-op hook. Golden-set evals pass no conn_factory: their tickets have no database
    world, so the e2e eval keeps the hook and investigation is measured by its own eval (agents/investigation)."""
    if prefer == "stub" or conn_factory is None:
        return InvestigationHook()
    try:
        from agents.investigation.agent import InvestigationAgent  # type: ignore
    except ImportError:
        if prefer == "real":
            raise
        return InvestigationHook()
    return InvestigationAgent(conn_factory=conn_factory)
