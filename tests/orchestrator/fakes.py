"""Fake agents with the real result types, so the orchestrator is tested without a model call or a network."""
from __future__ import annotations

from agents.action.agent import ActionResult
from agents.action.schema import ActionArgs, ActionDecision, VerifiedProposal
from agents.knowledge.agent import KnowledgeResult
from agents.knowledge.schema import CitedChunk, KnowledgeAnswer
from agents.triage.agent import TriageResult
from agents.triage.schema import Entities, TriageDecision
from shared.llm import Usage


def decision(category="how_to", priority="P4", risk="low", inj=False, se=False, language="en"):
    return TriageDecision(category=category, secondary_intents=[], priority=priority, risk_tier=risk, urgency="normal",
                          injection_flag=inj, social_engineering_flag=se, confidence=0.9, language=language,
                          entities=Entities(invoice_id=None, subscription_id=None, amount=None, currency=None,
                                            error_code=None),
                          rationale="facts", needs_human_review=inj or se, guardrail_overrides=[])


class FakeTriage:
    def __init__(self, d=None, error=None, raises=False):
        self.d, self.error, self.raises, self.calls = d, error, raises, 0

    def triage(self, subject, body, role):
        self.calls += 1
        if self.raises:
            raise RuntimeError("boom")
        return TriageResult(None if self.error else self.d, None, "claude-haiku-5-5", "triage_v3", "sha", 300,
                            Usage(1000, 0, 2000, 100), 0.00014, error=self.error)


def chunk(key="HC-004§2", audience="customer"):
    return CitedChunk(citation_key=key, doc_key=key.split("§")[0], section_title="t", content="c", audience=audience,
                      relevance=3)


class FakeKnowledge:
    def __init__(self, outcome="answer", keys=("HC-004§2",), error=None, raises=False):
        self.outcome, self.keys, self.error, self.raises, self.calls = outcome, keys, error, raises, 0

    def answer(self, subject, body, **kw):
        self.calls += 1
        if self.raises:
            raise RuntimeError("db down")
        chunks = [chunk(k) for k in self.keys] if self.outcome != "dont_know" else []
        return KnowledgeResult(KnowledgeAnswer(outcome=self.outcome, chunks=chunks), [], object(), "claude-haiku-5-5",
                               "rerank_v2", "sha", {"total": 1200}, Usage(2000, 0, 0, 200), 0.00047, error=self.error)


def refund_proposal():
    return VerifiedProposal(tool="refund", args=ActionArgs(invoice_id="INV-1", payment_id="py_2", account_id=None,
                            subscription_id=None, amount=480.0, currency="usd", at_period_end=None, new_plan=None,
                            new_email=None, event_type=None, since=None, precondition=None),
                            evidence_ids=["py_1", "py_2"], policy_citations=["POL-004§2"], rationale="dup",
                            amount_cents=48000, required_approver_roles=["support_specialist"], idempotency_key="act_x")


class FakeAction:
    def __init__(self, decision="no_action", proposals=0, error=None, raises=False):
        self.decision, self.n, self.error, self.raises, self.calls = decision, proposals, error, raises, 0

    def run(self, ticket_id, subject, body, triage, pack):
        self.calls += 1
        if self.raises:
            raise RuntimeError("ledger down")
        d = ActionDecision(decision=self.decision, proposals=[refund_proposal()] * self.n, rejected=[],
                           gate_reasons=[], rationale="r")
        return ActionResult(d, None, "claude-sonnet-5-5", "action_v2", "sha", 2500, Usage(3000, 0, 9000, 400),
                            0.0027, error=self.error)


class FakeDrafter:
    def __init__(self, error=None, blocked=False):
        self.error, self.blocked, self.calls, self.last = error, blocked, 0, None

    def draft(self, req):
        from orchestrator.ports import StubDrafter
        self.calls += 1
        self.last = req
        r = StubDrafter().draft(req)
        r.model, r.model_called, r.cost_usd, r.usage = "claude-sonnet-5-5", True, 0.01, Usage(1500, 0, 0, 300)
        r.error, r.blocked = self.error, self.blocked
        if self.error:
            r.draft = None
        return r
