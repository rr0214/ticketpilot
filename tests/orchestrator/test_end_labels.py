"""The three end labels, the $0 recheck of blocked tickets, and deadline alerts. No model calls."""
from datetime import datetime, timedelta, timezone

import pytest

from agents.investigation.schema import Finding, InvestigationResult, Lookup
from orchestrator import alerts, recheck as rc
from orchestrator.end_state import end_labels
from orchestrator.pipeline import Orchestrator, TicketIn
from orchestrator.routes import ROUTES, needs_investigation
from orchestrator.store import save
from shared.end_labels import BLOCKED, ESCALATED, OWNER_TEXT, ROUTE_OWNER, VERIFIED_COMPLETE, investigation_label, ticket_label

from .fakes import FakeAction, FakeDrafter, FakeKnowledge, FakeTriage, decision

psycopg = pytest.importorskip("psycopg")
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def label(**kw):
    return ticket_label(**{"ticket_status": "escalated", "route": "human_review", **kw})


def test_every_route_has_a_named_owner():
    assert set(ROUTE_OWNER) == set(ROUTES) and {o for o, _ in ROUTE_OWNER.values()} <= set(OWNER_TEXT)
    for r in ROUTES:
        assert label(route=r).label == ESCALATED and label(route=r).owner


@pytest.mark.parametrize("kw,expected,owner", [
    (dict(action_status="pending", action_type="refund"), ESCALATED, "support"),               # the $480 waits for Sam
    (dict(action_status="approved", action_type="refund", executable=True), BLOCKED, None),    # worker picks it up
    (dict(action_status="approved", action_type="refund", executable=True, held_by_switch=True), ESCALATED, "support"),
    (dict(action_status="approved", action_type="plan_change"), ESCALATED, "support"),         # a person carries it out
    (dict(action_status="executed", action_type="refund", execution_status="succeeded"), VERIFIED_COMPLETE, None),
    (dict(action_status="approved", action_type="refund", execution_status="failed"), ESCALATED, "support"),
    (dict(action_status="rejected", action_type="refund"), ESCALATED, "support"),
    (dict(route="auto_draft"), ESCALATED, "support"),                                          # a draft is not a sent reply
    (dict(flagged=True, action_status="executed", execution_status="succeeded"), ESCALATED, "support"),
    (dict(ticket_status="resolved"), VERIFIED_COMPLETE, None)])
def test_ticket_label(kw, expected, owner):
    got = label(**kw)
    assert (got.label, got.owner) == (expected, owner)


def test_unprocessed_ticket_has_no_label():
    assert label(route=None, ticket_status="new") is None


def test_a_found_cause_completes_the_investigation_but_not_the_ticket():
    assert investigation_label("found", "api_bug").label == VERIFIED_COMPLETE
    assert label(route="engineering_handoff", investigation={"status": "found"}).owner == "engineering"


def test_blocked_becomes_escalated_after_its_deadline_even_if_the_job_never_ran():
    inv = {"status": "blocked", "waiting_on": "py_1", "kind": "payment", "deadline": NOW}
    assert label(investigation=inv, now=NOW - timedelta(minutes=1)).label == BLOCKED
    late = label(investigation=inv, now=NOW + timedelta(minutes=1))
    assert (late.label, late.owner) == (ESCALATED, "billing_team")


@pytest.mark.parametrize("status,cat,named,owner", [
    ("inconclusive", "api_bug", "none", "engineering"), ("budget_exhausted", "billing_dispute", None, "billing_team"),
    ("inconclusive", "api_bug", "merchant", "support"), ("blocked", "billing_dispute", "none", "billing_team")])
def test_escalated_investigation_always_names_an_owner(status, cat, named, owner):
    got = investigation_label(status, cat, next_step_owner=named)      # blocked with no record named is escalated too
    assert (got.label, got.owner) == (ESCALATED, owner)


def test_pending_payment_triggers_the_loop_unless_something_was_proposed():
    assert needs_investigation("billing_dispute", "no_action", 0, payment_pending=True)
    assert not needs_investigation("billing_dispute", "no_action", 0)
    assert not needs_investigation("billing_dispute", "propose", 1, payment_pending=True)
    assert not needs_investigation("how_to", None, 0, payment_pending=True)


# ------------------------------------------------------------------------------- against the real schema (rolled back)
@pytest.fixture
def conn():
    from shared.db import connect
    try:
        c = connect()
    except psycopg.OperationalError:
        pytest.skip("no database")
    with c.transaction(force_rollback=True):
        yield c
    c.close()


class Investigator:
    def __init__(self, status="blocked", waiting_on="py_000195"):
        self.status, self.rec = status, waiting_on

    def investigate(self, *a, **kw):
        f = Finding(status=self.status, root_cause="", evidence=[], confidence="high", what_is_missing="bank answer",
                    waiting_on=self.rec, next_step_owner="none", injection_suspected=False)
        return InvestigationResult(status=self.status, model="m", finding=f, category="billing_dispute", waiting_kind="payment",
                                   waiting_status="pending", steps_used=1,
                                   lookups=[Lookup("list_payments", {}, True, '{"status":"pending"}', 5, "payments",
                                                   "2026-12-23T10:00:00+00:00")])


def run_ticket(tid="tkt_0012", action="need_more_evidence", inv=None):
    o = Orchestrator(triage_agent=FakeTriage(decision("billing_dispute", "P3", "medium")), knowledge_agent=FakeKnowledge(),
                     action_agent=FakeAction(action), drafter=FakeDrafter(), ledger=lambda t: object(),
                     investigator=inv or Investigator(), investigation_tools=lambda t: object())
    return o.run(TicketIn(tid, "s", "b", "admin", "cus_0032"))


def wall(conn):
    return conn.execute("select now()").fetchone()[0]


def test_each_lookup_is_stored_with_source_time_and_result(conn):
    save(conn, run_ticket())
    d = conn.execute("select detail from audit_log where ticket_id='tkt_0012' and step='investigate' "
                     "order by id desc limit 1").fetchone()[0]
    lk = d["lookups"][0]
    assert (lk["source"], lk["at"][:10], lk["result"]) == ("payments", "2026-12-23", '{"status":"pending"}')
    assert d["end_label"]["label"] == BLOCKED and d["waiting_status"] == "pending"


def test_recheck_waits_then_runs_once_when_the_record_settles(conn):
    save(conn, run_ticket())
    now, runs = wall(conn), []

    def rerun(tid):
        runs.append(tid)
        return run_ticket(tid, action="no_action", inv=Investigator("inconclusive", ""))
    mine = lambda cs: [c.verdict for c in cs if c.ticket_id == "tkt_0012"]  # noqa: E731
    assert mine(rc.recheck(conn, rerun, save, now=now)) == ["waiting"] and runs == []       # same data: no model run
    assert end_labels(conn, now)["tkt_0012"].label == BLOCKED
    conn.execute("update payments set status='succeeded' where id='py_000195'")
    assert mine(rc.recheck(conn, rerun, save, now=now, dry_run=True)) == ["settled"] and runs == []
    assert mine(rc.recheck(conn, rerun, save, now=now)) == ["settled"] and runs == ["tkt_0012"]
    assert mine(rc.recheck(conn, rerun, save, now=now)) == []                               # history, not run again
    assert runs == ["tkt_0012"] and end_labels(conn, now)["tkt_0012"].label == ESCALATED


def test_recheck_hands_over_after_the_deadline_once(conn):
    save(conn, run_ticket())
    late = wall(conn) + timedelta(days=8)
    mine = lambda: [c.verdict for c in rc.recheck(conn, None, save, now=late) if c.ticket_id == "tkt_0012"]  # noqa: E731
    assert mine() == ["gave_up"] and mine() == []
    got = end_labels(conn, wall(conn))["tkt_0012"]           # the recorded verdict, not the clock, decides here
    assert (got.label, got.owner) == (ESCALATED, "billing_team")


def test_recheck_stops_after_max_runs(conn):
    for _ in range(3):
        save(conn, run_ticket())
    conn.execute("update payments set status='succeeded' where id='py_000195'")
    assert [c.verdict for c in rc.check_all(conn, {"max_runs": 3, "give_up_after_hours": {"payment": 168}})
            if c.ticket_id == "tkt_0012"] == ["gave_up"]


def test_recheck_reads_only_the_senders_own_record(conn):
    assert rc.record_status(conn, "payment", "py_000195", "cus_0032") == "pending"
    assert rc.record_status(conn, "payment", "py_000195", "cus_0007") == "missing"


def test_alert_fires_once_near_and_once_overdue_with_owner_and_ask(conn):
    save(conn, run_ticket())
    due = conn.execute("select sla_due_at from tickets where id='tkt_0012'").fetchone()[0]
    mine = lambda now: [a for a in alerts.send(conn, now) if a.ticket_id == "tkt_0012"]  # noqa: E731
    assert mine(due - timedelta(hours=7)) == []               # P3 = 24 h window, the last quarter starts at 6 h
    near = mine(due - timedelta(hours=5))
    assert [a.stage for a in near] == ["near"] and near[0].owner == "support"
    assert "py_000195" in near[0].gap and "Tell the customer" in near[0].ask
    assert mine(due - timedelta(hours=4)) == []               # not repeated
    assert [a.stage for a in mine(due + timedelta(hours=1))] == ["overdue"]


def test_no_alert_once_the_customer_has_a_reply(conn):
    save(conn, run_ticket())
    due = conn.execute("select sla_due_at from tickets where id='tkt_0012'").fetchone()[0]
    conn.execute("update tickets set first_responded_at = now() where id='tkt_0012'")
    assert "tkt_0012" not in {a.ticket_id for a in alerts.due_alerts(conn, due + timedelta(hours=1))}
