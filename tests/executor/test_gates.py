"""Only approved rows run, approvals are re-checked at payment time, kill switches stop money, failures are final."""
import psycopg
import pytest

from executor import Executor, switches
from executor.ledgerly import LedgerlyPayments
from orchestrator.approval_gate import approve, decline

from .helpers import DOUBLE_CHARGE, approved_refund, pending_refund, refunds_for, steps

CHARGE = DOUBLE_CHARGE["charge"]


def ex(conn, db_url, **kw):
    return Executor(conn, provider=LedgerlyPayments(db_url, fail_next=kw.pop("fail_next", 0)), **kw)


def test_pending_and_declined_are_never_executed(conn, db_url):
    pending_refund(conn)
    d = pending_refund(conn, key="act_declined")
    decline(conn, d, approver="human:sam", approver_role="support_specialist", note="customer withdrew")
    assert ex(conn, db_url).run_once() == []
    assert refunds_for(conn, CHARGE) == []


def test_over_5k_waits_for_the_second_person(conn, db_url):
    big = dict(ticket="tkt_0005", customer="cus_0015", charge="py_000185", invoice=None, cents=600000,
               roles=("billing_team_lead", "finance_controller"))
    aid = pending_refund(conn, **big)
    approve(conn, aid, approver="human:lee", approver_role="billing_team_lead")
    assert ex(conn, db_url).run_once() == []                      # still pending: one of two people
    approve(conn, aid, approver="human:ana", approver_role="finance_controller")
    [o] = ex(conn, db_url).run_once()
    assert o.status == "executed" and refunds_for(conn, "py_000185")[0][1] == 600000


def test_executor_does_not_trust_a_mislabeled_big_proposal(conn, db_url):
    """Defense in depth: a $6,000 row wrongly marked 'one specialist' gets approved by the gate (it trusts the
    row's required roles), but the executor re-applies POL-010 itself and refuses to pay."""
    aid = approved_refund(conn, ticket="tkt_0005", customer="cus_0015", charge="py_000185", invoice=None,
                          cents=600000)
    [o] = ex(conn, db_url).run_once()
    assert o.status == "failed" and "two different human approvers" in o.detail["error"]
    assert o.detail["money_moved"] is False and refunds_for(conn, "py_000185") == []


@pytest.mark.parametrize("scope", ["global", "action:refund"])
def test_kill_switch_blocks_and_human_release_resumes(conn, db_url, scope):
    aid = approved_refund(conn)
    switches.engage(conn, scope, by="human:sam", reason="INC-42: Ledgerly refunds posting twice")
    assert [o.status for o in ex(conn, db_url).run_once()] == ["blocked"]
    assert [o.status for o in ex(conn, db_url).run_once()] == ["blocked"]
    assert refunds_for(conn, CHARGE) == []
    blocked_rows = [s for s in steps(conn, aid) if s[2] == "blocked"]
    assert len(blocked_rows) == 1                                  # one audit row per block, not one per poll
    with pytest.raises(psycopg.errors.RaiseException, match="only a named human"):
        switches.release(conn, scope, by="system:executor")
    switches.release(conn, scope, by="human:sam")
    assert [o.status for o in ex(conn, db_url).run_once()] == ["executed"]
    sw = conn.execute("select actor, outcome, detail->>'scope' from audit_log where step='kill_switch' order by id")
    assert sw.fetchall() == [("human:sam", "blocked", scope), ("human:sam", "ok", scope)]


def test_switch_pulled_between_claim_and_payment_stops_the_payment(conn, db_url):
    approved_refund(conn)

    class PullDuringCheck(Executor):
        def _precheck(self, row):
            switches.engage(self.conn, "action:refund", by="human:sam", reason="pulled mid-run")
            return super()._precheck(row)

    [o] = PullDuringCheck(conn, provider=LedgerlyPayments(db_url)).run_once()
    assert o.status == "blocked" and refunds_for(conn, CHARGE) == []
    switches.release(conn, "action:refund", by="human:sam")
    [o] = ex(conn, db_url).run_once()
    assert o.status == "executed" and o.detail["attempt"] == 2


def test_ledgerly_503_retries_with_the_same_key(conn, db_url):
    aid = approved_refund(conn)
    assert [o.status for o in ex(conn, db_url, fail_next=1).run_once()] == ["retry"]
    [o] = ex(conn, db_url).run_once()
    assert o.status == "executed" and o.detail["attempt"] == 2 and len(refunds_for(conn, CHARGE)) == 1
    keys = conn.execute("select distinct detail->>'idempotency_key' from audit_log where proposed_action_id=%s "
                        "and detail ? 'idempotency_key'", (aid,)).fetchall()
    assert len(keys) == 1


def test_circuit_breaker_trips_the_refund_switch(conn, db_url):
    for charge in ("py_000035", "py_000036", "py_000037"):
        approved_refund(conn, charge=charge)
    outs = ex(conn, db_url, fail_next=10).run_once()
    assert [o.status for o in outs] == ["retry"] * 3
    st = switches.states(conn)["action:refund"]
    assert st["engaged"] and st["changed_by"] == "system:executor" and "circuit breaker" in st["reason"]


def test_over_refund_is_a_final_failure(conn, db_url):
    """Someone already refunded the duplicate by hand in Ledgerly: refundable is $0, the executor stops."""
    LedgerlyPayments(db_url).refund(charge_id=CHARGE, amount_cents=48000, currency="usd", customer_id="cus_0007",
                                    idempotency_key="manual-dashboard-refund")
    aid = approved_refund(conn)
    [o] = ex(conn, db_url).run_once()
    assert o.status == "failed" and "exceeds the refundable 0.00" in o.detail["error"]
    assert len(refunds_for(conn, CHARGE)) == 1
    assert conn.execute("select status from proposed_actions where id=%s", (aid,)).fetchone()[0] == "failed"


def test_database_refuses_shortcuts(conn, db_url):
    aid = approved_refund(conn)
    with pytest.raises(psycopg.errors.RaiseException, match="no matching executed execution record"):
        conn.execute("update proposed_actions set status='executed', executed_at=now() where id=%s", (aid,))
    [o] = ex(conn, db_url).run_once()
    with pytest.raises(psycopg.errors.RaiseException, match="already succeeded and final"):
        conn.execute("update action_executions set status='in_progress' where proposed_action_id=%s", (aid,))
    with pytest.raises(psycopg.errors.RaiseException, match="cannot be deleted"):
        conn.execute("delete from kill_switches where scope='global'")
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute("""insert into payments (id, customer_id, type, status, amount_cents, refunded_payment_id,
                                              idempotency_key, created_at)
                        values ('py_999999', 'cus_0007', 'refund', 'succeeded', 48000, %s, %s, now())""",
                     (CHARGE, o.detail["idempotency_key"]))


@pytest.mark.xfail(strict=True, reason="known gap, 2026-12-28: only the charge being refunded is re-read, not the invoice")
def test_coworker_already_refunded_the_other_duplicate(conn, db_url):
    """tkt_0007 was charged $480 twice. A coworker refunds the first charge; our approved refund of the second must
    then stop, or the customer gets $960 back. Remove the xfail when the executor re-reads the whole invoice."""
    aid = approved_refund(conn)
    ledgerly = LedgerlyPayments(db_url)
    ledgerly.refund(charge_id="py_000038", amount_cents=48000, currency="usd", customer_id="cus_0007",
                    idempotency_key="coworker")
    Executor(conn, ledgerly).run_once(aid)
    assert refunds_for(conn, "py_000178") == []
