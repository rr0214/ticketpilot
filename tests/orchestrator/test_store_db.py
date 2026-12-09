"""Persisting a run against the real schema (rolled back). Skips without a database."""
import pytest

from orchestrator.pipeline import Orchestrator, TicketIn
from orchestrator.store import save

from .fakes import FakeAction, FakeDrafter, FakeKnowledge, FakeTriage, decision

psycopg = pytest.importorskip("psycopg")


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


def _run(triage, action=None):
    o = Orchestrator(triage_agent=triage, knowledge_agent=FakeKnowledge(), action_agent=action or FakeAction(),
                     drafter=FakeDrafter(), ledger=lambda t: object())
    return o.run(TicketIn("tkt_0007", "s", "b", "billing_admin", "cus_0007"))


def test_refund_run_persists_everything_in_one_go(conn):
    run = _run(FakeTriage(decision("billing_dispute", "P3", "high")), FakeAction("propose", 1))
    rid = save(conn, run)
    r = conn.execute("select route, cost_usd, proposed_action_ids, draft->>'mode', jsonb_array_length(steps), "
                     "triage_result_id from pipeline_runs where id=%s", (rid,)).fetchone()
    assert r[0] == "human_approval" and float(r[1]) == pytest.approx(run.cost_usd, abs=1e-6)
    assert len(r[2]) == 1 and r[3] == "answer" and r[4] == 4 and r[5] is not None
    st = conn.execute("select status, priority, sla_due_at - created_at from tickets where id='tkt_0007'").fetchone()
    assert st[0] == "awaiting_approval" and st[1] == "P3" and st[2].total_seconds() == 1440 * 60
    steps = [s for (s,) in conn.execute("select step from audit_log where ticket_id='tkt_0007' and created_at = now() "
                                         "order by id").fetchall()]
    assert steps == ["triage", "retrieve", "propose", "draft", "route"]
    pa = conn.execute("select status from proposed_actions where id=%s", (r[2][0],)).fetchone()[0]
    assert pa == "pending"


def test_flagged_ticket_records_why_there_is_no_draft(conn):
    save(conn, _run(FakeTriage(decision("billing_dispute", "P2", "high", inj=True, se=True))))
    d = conn.execute("select outcome, detail from audit_log where ticket_id='tkt_0007' and step='draft' "
                     "order by id desc limit 1").fetchone()
    assert d[0] == "blocked" and d[1]["draft"] is None and "flagged" in d[1]["skipped_reason"]


def test_failed_triage_is_still_recorded(conn):
    rid = save(conn, _run(FakeTriage(error="stop_reason=refusal")))
    r = conn.execute("select route, failed_step from pipeline_runs where id=%s", (rid,)).fetchone()
    assert r == ("human_review", "triage")
    assert conn.execute("select status from tickets where id='tkt_0007'").fetchone()[0] == "escalated"


def test_pipeline_runs_is_append_only(conn):
    rid = save(conn, _run(FakeTriage(decision())))
    with pytest.raises(psycopg.errors.RaiseException):
        with conn.transaction():
            conn.execute("update pipeline_runs set route='auto_draft' where id=%s", (rid,))


def test_failed_step_cannot_land_on_an_ai_route(conn):
    with pytest.raises(psycopg.errors.CheckViolation):
        with conn.transaction():
            conn.execute("""insert into pipeline_runs (ticket_id, route, failed_step, latency_ms, orchestrator_version)
                            values ('tkt_0007', 'auto_draft', 'knowledge', 1, 't')""")
