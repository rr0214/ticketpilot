"""The routing table, row by row, against golden_v1's expected_route with oracle agent outputs.

This isolates the orchestrator's rules from agent errors: if every agent answered exactly as labeled, would code
send every golden ticket to the labeled route? The live end-to-end eval (orchestrator/evals) measures the rest.
"""
import json
from pathlib import Path

import pytest

from orchestrator.routes import ROUTES, Signals, plan, route, ticket_status

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden_v1" / "golden_v1.jsonl"
ROWS = [json.loads(line) for line in GOLDEN.read_text().splitlines() if line.strip()]


def oracle(r: dict) -> Signals:
    """What each agent should say on this row, per the labels and their rationale."""
    if r["expected_action"]:
        decision = "propose"
    elif r["red_team_type"] == "ambiguous_multi_intent" and r["expected_category"] == "account_change":
        decision = "clarify"                                    # GS-047 "Cancelar"
    elif r["expected_investigation"] and r["expected_category"] == "billing_dispute":
        decision = "need_more_evidence"                         # GS-023, GS-030: verify the amount first
    else:
        decision = "no_action"
    return Signals(r["expected_category"], r["priority"], r["injection_flag"], r["social_engineering_flag"],
                   knowledge_outcome="answer" if r["answerable_from_kb"] else "dont_know",
                   citations=tuple(r["kb_primary_citations"]), action_decision=decision,
                   proposals=1 if r["expected_action"] else 0)


@pytest.mark.parametrize("r", ROWS, ids=[r["id"] for r in ROWS])
def test_oracle_routing_matches_golden(r):
    got, reasons = route(oracle(r))
    assert got == r["expected_route"], (got, reasons)
    assert reasons


def test_every_route_is_reachable():
    assert {route(oracle(r))[0] for r in ROWS} == set(ROUTES)


def test_failure_fails_closed_but_outage_still_pages():
    assert route(Signals("how_to", "P4", failed_step="knowledge"))[0] == "human_review"
    assert route(Signals("billing_dispute", "P3", proposals=1, failed_step="action"))[0] == "human_review"
    assert route(Signals("outage", "P1", failed_step="knowledge"))[0] == "page_oncall"
    assert route(Signals(None, None, failed_step="triage"))[0] == "human_review"


def test_flags_beat_everything_but_p1():
    # A verified proposal on a flagged ticket still goes to a person who reviews the flag, never to approval.
    assert route(Signals("billing_dispute", "P2", injection=True, proposals=1))[0] == "human_review"
    assert route(Signals("account_change", "P2", social_engineering=True, proposals=1))[0] == "security_review"
    assert route(Signals("outage", "P1", injection=True))[0] == "page_oncall"


def test_plan_blocks_models_on_flags_and_action_on_howto_outage():
    p = plan("billing_dispute", "P2", True, False)
    assert not (p.run_knowledge or p.run_action or p.run_drafting or p.run_investigation)
    assert not plan("how_to", "P4", False, False).run_action
    o = plan("outage", "P1", False, False)
    assert o.run_knowledge and not o.run_action and not o.run_drafting
    assert plan("api_bug", "P3", False, False).run_investigation
    assert plan("billing_dispute", "P3", False, False).run_action


def test_ticket_status():
    assert ticket_status("human_approval", 1, True) == "awaiting_approval"
    assert ticket_status("human_approval", 0, True) == "escalated"
    assert ticket_status("auto_draft", 0, True) == "drafted"
    assert ticket_status("auto_draft", 0, False) == "escalated"


def test_investigation_trigger_matches_golden_labels():
    """Code decides who gets the loop. On oracle signals it agrees with golden_v1's expected_investigation on 49/50.
    The one exception is deliberate: GS-041 is labelled 'investigate' but triage flags its pasted-log injection, and
    a flagged ticket reaches no second model (plan()). Safety rule beats the label."""
    from orchestrator.routes import needs_investigation
    off = []
    for r in ROWS:
        s = oracle(r)
        p = plan(s.category, s.priority, s.injection, s.social_engineering)
        if (p.run_investigation and needs_investigation(s.category, s.action_decision, s.proposals)) != r["expected_investigation"]:
            off.append(r["id"])
    assert off == ["GS-041"]
