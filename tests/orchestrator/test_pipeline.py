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
