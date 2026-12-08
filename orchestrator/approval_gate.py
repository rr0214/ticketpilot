"""The human approval gate: the only code path that turns a pending proposal into an approved one.

The approval console calls these three functions. Nothing here calls a model, and nothing here executes a
refund: approval and execution are separate steps, so an executor (not built yet) can check status, preconditions
and the idempotency key again at the moment money moves.

    from orchestrator.approval_gate import list_pending, approve, decline
    approve(conn, 42, approver="human:sam", approver_role="support_specialist")

Rules (POL-010), enforced here AND by database triggers (migration 20261208100000):
  - only humans approve: approver ids must start with "human:"
  - a proposal names the roles it needs; two roles means two DIFFERENT people (refunds over $5,000)
  - a Billing Team Lead can cover a Support Specialist requirement, never the reverse
  - a precondition (identity verified, merchant fixed their handler) must be confirmed by the approver
  - a decline needs a reason; decided proposals cannot be decided again; every decision is audited
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

import psycopg

ROLES = ("support_specialist", "billing_team_lead", "finance_controller", "account_executive")
COVERS = {"billing_team_lead": {"billing_team_lead", "support_specialist"}}


class ApprovalError(Exception):
    """The decision was refused. Nothing was written."""


@dataclass
class GateResult:
    action_id: int
    status: str
    remaining_roles: list[str] = field(default_factory=list)
    approvers: list[str] = field(default_factory=list)


def _covers(approver_role: str, required: str) -> bool:
    return required in COVERS.get(approver_role, {approver_role})


def remaining_roles(required: list[str], approvals: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """Greedy match of required roles to DISTINCT approvers (approver, role). Returns (unmet roles, approvers used).
    Required roles are matched most-specific first so a team lead is not spent on a specialist slot needlessly."""
    order = sorted(required, key=lambda r: r == "support_specialist")
    used: list[str] = []
    unmet = []
    for req in order:
        who = next((a for a, role in approvals if a not in used and _covers(role, req)), None)
        if who:
            used.append(who)
        else:
            unmet.append(req)
    return unmet, used


def _check_actor(approver: str, approver_role: str) -> None:
    if not approver.startswith("human:") or len(approver) <= len("human:"):
        raise ApprovalError("only a named human can decide (approver must look like 'human:<name>')")
    if approver_role not in ROLES:
        raise ApprovalError(f"unknown approver role {approver_role!r}")


def _lock(conn: psycopg.Connection, action_id: int) -> dict:
    cur = conn.execute("""select id, ticket_id, status, required_approver_roles, precondition, action_type, amount_cents
                          from proposed_actions where id=%s for update""", (action_id,))
    row = cur.fetchone()
    if not row:
        raise ApprovalError(f"proposal {action_id} not found")
    cols = [c.name for c in cur.description]
    rec = dict(zip(cols, row))
    if rec["status"] != "pending":
        raise ApprovalError(f"proposal {action_id} is already {rec['status']}")
    return rec


def _approvals(conn: psycopg.Connection, action_id: int) -> list[tuple[str, str]]:
    return [(a, r) for a, r in conn.execute(
        "select approver, approver_role from action_approvals where proposed_action_id=%s and decision='approve' order by id",
        (action_id,)).fetchall()]


def _audit(conn, rec: dict, approver: str, step: str, detail: dict) -> None:
    conn.execute("""insert into audit_log (ticket_id, proposed_action_id, step, actor, outcome, detail)
                    values (%s,%s,%s,%s,'ok',%s)""",
                 (rec["ticket_id"], rec["id"], step, approver, json.dumps(detail)))


def approve(conn: psycopg.Connection, action_id: int, *, approver: str, approver_role: str,
            note: Optional[str] = None, precondition_confirmed: bool = False) -> GateResult:
    _check_actor(approver, approver_role)
    with conn.transaction():
        rec = _lock(conn, action_id)
        if rec["precondition"] and not precondition_confirmed:
            raise ApprovalError(f"confirm the precondition first: {rec['precondition']}")
        prior = _approvals(conn, action_id)
        if any(a == approver for a, _ in prior):
            raise ApprovalError("you already approved this proposal; a second approval must come from someone else")
        unmet, _ = remaining_roles(rec["required_approver_roles"], prior)
        if not any(_covers(approver_role, r) for r in unmet):
            raise ApprovalError(f"role {approver_role} cannot approve this; still needed: {', '.join(unmet)}")
        conn.execute("""insert into action_approvals (proposed_action_id, approver, approver_role, decision, note)
                        values (%s,%s,%s,'approve',%s)""", (action_id, approver, approver_role, note))
        unmet, used = remaining_roles(rec["required_approver_roles"], prior + [(approver, approver_role)])
        status = "pending"
        if not unmet:
            conn.execute("""update proposed_actions set status='approved', approved_by=%s, decided_at=now(),
                            decision_note=%s where id=%s""", (", ".join(used), note, action_id))
            status = "approved"
        _audit(conn, rec, approver, "approve", {"approver_role": approver_role, "status": status,
                                                "remaining_roles": unmet, "precondition_confirmed": precondition_confirmed})
    return GateResult(action_id, status, unmet, used)


def decline(conn: psycopg.Connection, action_id: int, *, approver: str, approver_role: str, note: str) -> GateResult:
    _check_actor(approver, approver_role)
    if not note or not note.strip():
        raise ApprovalError("a decline needs a reason (it trains the next prompt version and explains the outcome)")
    with conn.transaction():
        rec = _lock(conn, action_id)
        conn.execute("""insert into action_approvals (proposed_action_id, approver, approver_role, decision, note)
                        values (%s,%s,%s,'decline',%s)""", (action_id, approver, approver_role, note))
        conn.execute("""update proposed_actions set status='rejected', approved_by=%s, decided_at=now(), decision_note=%s
                        where id=%s""", (approver, note, action_id))
        _audit(conn, rec, approver, "decline", {"approver_role": approver_role, "note": note})
    return GateResult(action_id, "rejected", [], [approver])


def list_pending(conn: psycopg.Connection, limit: int = 50) -> list[dict]:
    """Everything the reviewer needs on one screen (ADR 0004): ticket, proposal, evidence, policy, approvals so far."""
    cur = conn.execute("""
        select pa.id, pa.ticket_id, t.subject, t.body, pa.customer_id, c.name as customer_name, pa.action_type,
               pa.params, pa.amount_cents, pa.currency, pa.risk_tier, pa.rationale, pa.evidence, pa.policy_citations,
               pa.precondition, pa.required_approver_roles, pa.proposed_by, pa.created_at,
               coalesce((select json_agg(json_build_object('approver', a.approver, 'role', a.approver_role,
                                                           'at', a.created_at) order by a.id)
                         from action_approvals a where a.proposed_action_id = pa.id and a.decision = 'approve'),
                        '[]') as approvals
          from proposed_actions pa
          join tickets t on t.id = pa.ticket_id
          left join customers c on c.id = pa.customer_id
         where pa.status = 'pending'
         order by pa.created_at
         limit %s""", (limit,))
    cols = [c.name for c in cur.description]
    out = []
    for row in cur.fetchall():
        rec = dict(zip(cols, row))
        unmet, _ = remaining_roles(rec["required_approver_roles"], [(a["approver"], a["role"]) for a in rec["approvals"]])
        rec["remaining_roles"] = unmet
        out.append(rec)
    return out
