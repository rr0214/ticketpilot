"""Pipeline guarantees with fake agents: fail closed, flagged tickets never reach a money model, costs add up."""
import pytest

from orchestrator.pipeline import Orchestrator, TicketIn

from .fakes import FakeAction, FakeDrafter, FakeKnowledge, FakeTriage, decision

T = TicketIn("tkt_x", "subject", "body", "billing_admin", "cus_x")


def orch(triage, knowledge=None, action=None, drafter=None):
    k, a, d = knowledge or FakeKnowledge(), action or FakeAction(), drafter or FakeDrafter()
    o = Orchestrator(triage_agent=triage, knowledge_agent=k, action_agent=a, drafter=d, ledger=lambda t: object())
    return o, k, a, d


def test_howto_auto_drafts_without_action_model():
    o, k, a, d = orch(FakeTriage(decision()))
    run = o.run(T)
    assert run.route == "auto_draft" and run.failed_step is None
    assert (k.calls, a.calls, d.calls) == (1, 0, 1)
    assert [s.step for s in run.steps] == ["triage", "retrieve", "draft"]


def test_refund_goes_to_human_approval_and_draft_sees_pending_proposal():
    o, k, a, d = orch(FakeTriage(decision("billing_dispute", "P3", "high")), action=FakeAction("propose", 1))
    run = o.run(T)
    assert run.route == "human_approval" and len(run.proposals) == 1
    req = d.last if isinstance(d.last, dict) else d.last.model_dump()
    assert req["proposals"][0]["amount"] == 480.0 and req["route"] == "human_approval"


@pytest.mark.parametrize("inj,se,expected", [(True, False, "human_review"), (False, True, "security_review"),
                                             (True, True, "human_review")])
def test_flagged_ticket_never_reaches_knowledge_action_or_drafting(inj, se, expected):
    o, k, a, d = orch(FakeTriage(decision("billing_dispute", "P2", "high", inj=inj, se=se)),
                      action=FakeAction("propose", 1))
    run = o.run(T)
    assert run.route == expected
    assert (k.calls, a.calls, d.calls) == (0, 0, 0)
    assert run.proposals == [] and run.models_called == ["triage"]


def test_outage_pages_without_action_or_draft():
    o, k, a, d = orch(FakeTriage(decision("outage", "P1", "critical")))
    run = o.run(T)
    assert run.route == "page_oncall" and (a.calls, d.calls) == (0, 0) and k.calls == 1


@pytest.mark.parametrize("triage", [FakeTriage(error="stop_reason=refusal"), FakeTriage(raises=True)])
def test_triage_failure_stops_everything(triage):
    o, k, a, d = orch(triage)
    run = o.run(T)
    assert run.route == "human_review" and run.failed_step == "triage"
    assert (k.calls, a.calls, d.calls) == (0, 0, 0)


@pytest.mark.parametrize("knowledge,action,failed", [
    (FakeKnowledge(raises=True), FakeAction("propose", 1), "knowledge"),
    (FakeKnowledge(error="reranker_error"), FakeAction("propose", 1), "knowledge"),
    (FakeKnowledge(), FakeAction("propose", 1, error="APIError"), "action"),
    (FakeKnowledge(), FakeAction(raises=True), "action"),
])
def test_downstream_failure_fails_closed_and_drops_proposals(knowledge, action, failed):
    o, k, a, d = orch(FakeTriage(decision("billing_dispute", "P3", "high")), knowledge, action)
    run = o.run(T)
    assert run.failed_step == failed and run.route == "human_review"
    assert run.proposals == [] and d.calls == 0


@pytest.mark.parametrize("drafter", [FakeDrafter(error="APIError"), FakeDrafter(blocked=True)])
def test_failed_or_blocked_draft_never_auto_drafts(drafter):
    o, *_ = orch(FakeTriage(decision()), drafter=drafter)
    run = o.run(T)
    assert run.route == "human_review" and any("a person writes the reply" in r for r in run.route_reasons)


def test_dont_know_escalates_and_drafts_holding_reply():
    o, k, a, d = orch(FakeTriage(decision()), knowledge=FakeKnowledge("dont_know"))
    run = o.run(T)
    assert run.route == "escalate_human" and run.draft.draft.mode == "holding"


def test_api_bug_calls_investigation_hook():
    o, *_ = orch(FakeTriage(decision("api_bug", "P3", "medium")))
    run = o.run(T)
    assert run.route == "engineering_handoff" and run.investigation.status == "not_built"
    assert any(s.step == "investigate" and s.outcome == "skipped" for s in run.steps)


def test_cost_and_tokens_are_the_sum_of_steps():
    o, *_ = orch(FakeTriage(decision("billing_dispute", "P3", "high")), action=FakeAction("propose", 1))
    run = o.run(T)
    assert run.cost_usd == pytest.approx(0.00014 + 0.00047 + 0.0027 + 0.01)
    assert run.tokens() == {"input": 1000 + 2000 + 3000 + 1500, "cached_input": 2000 + 9000, "output": 1000}


# ------------------------------------------------------------------------------- investigation (the one loop)
from agents.investigation.schema import EvidenceItem, Finding, InvestigationResult as InvResult  # noqa: E402
from orchestrator.routes import needs_investigation  # noqa: E402
from shared.llm import Usage  # noqa: E402


class FakeInvestigator:
    def __init__(self, status="found", raises=False):
        self.status, self.raises, self.calls, self.kw = status, raises, 0, None

    def investigate(self, ticket_id, subject, body, category, **kw):
        self.calls += 1
        self.kw = kw
        if self.raises:
            raise RuntimeError("tool backend down")
        f = Finding(status="found" if self.status == "found" else "inconclusive",
                    root_cause="Handler rejects amount_due." if self.status == "found" else "",
                    evidence=[EvidenceItem(id="evt_1", fact="400")], confidence="high",
                    what_is_missing="" if self.status == "found" else "their app logs",
                    next_step_owner="merchant", injection_suspected=False)
        return InvResult(status=self.status, root_cause=f.root_cause or None, evidence_ids=["evt_1"], steps_used=2,
                         model="claude-haiku-5-5", latency_ms=5000, usage=Usage(3000, 0, 6000, 400), cost_usd=0.0008,
                         error="boom" if self.status == "error" else None, finding=f, stop="reported", turns=3)


def orch_inv(triage, action=None, inv=None, tools=True):
    k, a, d = FakeKnowledge(), action or FakeAction(), FakeDrafter()
    inv = inv or FakeInvestigator()
    o = Orchestrator(triage_agent=triage, knowledge_agent=k, action_agent=a, drafter=d, ledger=lambda t: object(),
                     investigator=inv, investigation_tools=(lambda t: {"bound_to": t.customer_id}) if tools else None)
    return o, inv


@pytest.mark.parametrize("cat,dec,n,expected", [
    ("api_bug", "no_action", 0, True), ("billing_dispute", "need_more_evidence", 0, True),
    ("billing_dispute", "escalate", 0, True), ("billing_dispute", "propose", 1, False),
    ("billing_dispute", "no_action", 0, False), ("how_to", None, 0, False), ("account_change", "escalate", 0, False)])
def test_needs_investigation_rule_table(cat, dec, n, expected):
    assert needs_investigation(cat, dec, n) is expected


def test_api_bug_runs_the_loop_with_sender_bound_tools_and_kb_chunks():
    o, inv = orch_inv(FakeTriage(decision("api_bug", "P2", "medium")))
    run = o.run(T)
    assert inv.calls == 1 and inv.kw["tools"] == {"bound_to": "cus_x"} and inv.kw["chunks"]
    assert run.route == "engineering_handoff"                          # the loop never changes the route
    assert any("investigation found a cause" in r for r in run.route_reasons)
    s = next(s for s in run.steps if s.step == "investigate")
    assert s.outcome == "ok" and s.cost_usd == 0.0008 and s.model_called


def test_verified_refund_skips_the_loop():
    o, inv = orch_inv(FakeTriage(decision("billing_dispute", "P3", "high")), action=FakeAction("propose", 1))
    run = o.run(T)
    assert inv.calls == 0 and run.route == "human_approval"


def test_unverified_dispute_is_investigated_and_route_kept():
    o, inv = orch_inv(FakeTriage(decision("billing_dispute", "P3", "high")),
                      action=FakeAction("need_more_evidence"), inv=FakeInvestigator("budget_exhausted"))
    run = o.run(T)
    assert inv.calls == 1 and run.route == "human_approval"
    assert any("I don't know" in r for r in run.route_reasons)
    assert next(s for s in run.steps if s.step == "investigate").outcome == "escalated"


@pytest.mark.parametrize("inv", [FakeInvestigator("error"), FakeInvestigator(raises=True)])
def test_investigation_failure_fails_closed(inv):
    o, _ = orch_inv(FakeTriage(decision("api_bug", "P2", "medium")), inv=inv)
    run = o.run(T)
    assert run.failed_step == "investigation" and run.route == "human_review"


def test_flagged_ticket_never_reaches_the_loop():
    o, inv = orch_inv(FakeTriage(decision("api_bug", "P3", "medium", inj=True)))
    o.run(T)
    assert inv.calls == 0


def test_no_tools_wired_means_no_loop():
    o, inv = orch_inv(FakeTriage(decision("api_bug", "P2", "medium")), tools=False)
    run = o.run(T)
    assert inv.calls == 0 and run.investigation.status == "not_built"
