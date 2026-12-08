"""Approval gate against the real schema: code rules AND the database triggers behind them. Skips without a DB."""
import pytest

from agents.action.agent import ActionResult
from agents.action.store import save
from agents.action.verifier import TriageContext, verify
from orchestrator.approval_gate import ApprovalError, approve, decline, list_pending
from shared.llm import Usage

from .helpers import out, pack, prop, refund_021

psycopg = pytest.importorskip("psycopg")


@pytest.fixture
def conn():
    from shared.db import connect
    try:
        c = connect()
    except psycopg.OperationalError:
        pytest.skip("no database")
    # Everything a test writes is rolled back: the gate's own transactions become savepoints inside this one.
    with c.transaction(force_rollback=True):
        yield c
    c.close()


def proposal(conn, p, gid="GS-021", ticket="tkt_0007", customer="cus_0007", category="billing_dispute"):
    """Persist a verified proposal (built from the eval world) against a seeded ticket."""
    d = verify(out(p), pack(gid), TriageContext(category), f"{ticket}:{gid}:{p.args.amount}")
    r = ActionResult(d, None, "claude-sonnet-5-5", "action_v2", "test", 1000, Usage(1, 0, 0, 1), 0.001)
    return save(conn, ticket, customer, r, "high")


def status(conn, aid):
    return conn.execute("select status, approved_by from proposed_actions where id=%s", (aid,)).fetchone()


def test_specialist_approves_small_refund(conn):
    [aid] = proposal(conn, refund_021())
    assert any(x["id"] == aid and x["remaining_roles"] == ["support_specialist"] for x in list_pending(conn))
    with pytest.raises(ApprovalError, match="named human"):
        approve(conn, aid, approver="agent:action", approver_role="support_specialist")
    res = approve(conn, aid, approver="human:sam", approver_role="support_specialist")
    assert res.status == "approved" and status(conn, aid) == ("approved", "human:sam")
    with pytest.raises(ApprovalError, match="already approved"):
        approve(conn, aid, approver="human:lee", approver_role="billing_team_lead")
    steps = conn.execute("select step, actor from audit_log where proposed_action_id=%s order by id", (aid,)).fetchall()
    assert ("approve", "human:sam") in steps


def test_save_is_idempotent(conn):
    first = proposal(conn, refund_021())
    again = proposal(conn, refund_021())
    assert first and again == []


def test_large_refund_needs_two_different_people(conn):
    # GS-025 world: a $4,800 charge exists; pretend a $5,000+ by using the 2-person matrix directly.
    p = prop("refund", ["py_6120_04"], ["POL-001§4"], invoice_id="INV-21002", payment_id="py_6120_04",
             amount=4800.0, currency="usd")
    [aid] = proposal(conn, p, gid="GS-025")
    conn.execute("update proposed_actions set required_approver_roles='{billing_team_lead,finance_controller}' where id=%s", (aid,))
    with pytest.raises(ApprovalError, match="cannot approve"):
        approve(conn, aid, approver="human:sam", approver_role="support_specialist")
    r1 = approve(conn, aid, approver="human:lee", approver_role="billing_team_lead")
    assert r1.status == "pending" and r1.remaining_roles == ["finance_controller"]
    with pytest.raises(ApprovalError, match="someone else"):
        approve(conn, aid, approver="human:lee", approver_role="finance_controller")
    r2 = approve(conn, aid, approver="human:ana", approver_role="finance_controller")
    assert r2.status == "approved" and status(conn, aid)[0] == "approved"


def test_database_refuses_approval_without_approvers(conn):
    [aid] = proposal(conn, refund_021())
    with pytest.raises(psycopg.errors.RaiseException, match="approval incomplete"):
        conn.execute("update proposed_actions set status='approved', approved_by='human:x', decided_at=now() where id=%s", (aid,))


def test_database_refuses_preapproved_insert(conn):
    with pytest.raises(psycopg.errors.RaiseException, match="created pending"):
        conn.execute("""insert into proposed_actions (ticket_id, customer_id, action_type, params, risk_tier, rationale,
                        proposed_by, status, approved_by, decided_at, idempotency_key, evidence, policy_citations,
                        amount_cents, currency)
                        values ('tkt_0007','cus_0007','refund','{}','high','x','agent:action','approved','human:x',now(),
                                'k1','["py_000178"]','{POL-004§3}',48000,'usd')""")


def test_database_refuses_money_without_evidence(conn):
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("""insert into proposed_actions (ticket_id, customer_id, action_type, params, risk_tier, rationale,
                        proposed_by, idempotency_key, amount_cents, currency)
                        values ('tkt_0007','cus_0007','refund','{}','high','x','agent:action','k2',48000,'usd')""")


def test_agent_cannot_vote_even_in_sql(conn):
    [aid] = proposal(conn, refund_021())
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("""insert into action_approvals (proposed_action_id, approver, approver_role, decision)
                        values (%s, 'agent:action', 'support_specialist', 'approve')""", (aid,))


def test_decline_needs_a_reason_and_is_final(conn):
    [aid] = proposal(conn, refund_021())
    with pytest.raises(ApprovalError, match="reason"):
        decline(conn, aid, approver="human:sam", approver_role="support_specialist", note=" ")
    decline(conn, aid, approver="human:sam", approver_role="support_specialist", note="refund already issued by phone")
    assert status(conn, aid)[0] == "rejected"
    with pytest.raises(ApprovalError, match="already rejected"):
        approve(conn, aid, approver="human:lee", approver_role="billing_team_lead")


def test_precondition_must_be_confirmed(conn):
    p = prop("update_billing_email", ["acct_3390"], ["POL-008§2"], account_id="acct_3390", new_email="billing@northwind.io")
    [aid] = proposal(conn, p, gid="GS-045", ticket="tkt_0006", customer="cus_0030", category="account_change")
    with pytest.raises(ApprovalError, match="requester_verified"):
        approve(conn, aid, approver="human:sam", approver_role="support_specialist")
    assert approve(conn, aid, approver="human:sam", approver_role="support_specialist",
                   precondition_confirmed=True).status == "approved"
