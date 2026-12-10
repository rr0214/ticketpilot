"""Build approved proposals the way production does: insert pending (as the action agent's store would), then
approve through the real approval gate (code + DB triggers)."""
import json

from orchestrator.approval_gate import approve

DOUBLE_CHARGE = dict(ticket="tkt_0007", customer="cus_0007", charge="py_000178", invoice="in_000032", cents=48000)


def pending_refund(conn, *, ticket=DOUBLE_CHARGE["ticket"], customer=DOUBLE_CHARGE["customer"],
                   charge=DOUBLE_CHARGE["charge"], invoice=DOUBLE_CHARGE["invoice"], cents=DOUBLE_CHARGE["cents"],
                   roles=("support_specialist",), key=None, currency="usd") -> int:
    params = {"payment_id": charge, "invoice_id": invoice, "amount": cents / 100, "currency": currency}
    return conn.execute(
        """insert into proposed_actions (ticket_id, customer_id, action_type, params, amount_cents, currency, risk_tier,
                                         rationale, evidence, proposed_by, idempotency_key, required_approver_roles,
                                         policy_citations)
           values (%s,%s,'refund',%s,%s,%s,'high','test refund',%s,'agent:action@test',%s,%s,'{POL-004§3}')
           returning id""",
        (ticket, customer, json.dumps(params), cents, currency, json.dumps([charge]),
         key or f"act_test_{ticket}_{charge}_{cents}", list(roles))).fetchone()[0]


def approved_refund(conn, approvers=(("human:sam", "support_specialist"),), **kw) -> int:
    aid = pending_refund(conn, **kw)
    with conn.transaction():
        for who, role in approvers:
            approve(conn, aid, approver=who, approver_role=role)
    return aid


def refunds_for(conn, charge: str) -> list[tuple]:
    return conn.execute("""select id, amount_cents, idempotency_key from payments
                           where type = 'refund' and refunded_payment_id = %s order by id""", (charge,)).fetchall()


def steps(conn, aid: int) -> list[tuple]:
    return conn.execute("""select step, actor, outcome from audit_log where proposed_action_id = %s order by id""",
                        (aid,)).fetchall()
