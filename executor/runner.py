"""The executor: plain code, no model. Carries out human-approved actions exactly once.

    ex = Executor(conn)                    # conn: any psycopg connection; every step is its own transaction
    ex.run_once()                          # everything approved and not yet executed
    ex.run_once(action_id=7)               # one proposal (what the console's "Run executor" button does)

Exactly-once = at-least-once delivery + an idempotent receiver. Per action:

    1. CLAIM    (txn) lock the approved proposal, write action_executions = in_progress with a 60 s lease,
                audit 'execute_start'. This write-ahead record exists BEFORE any money moves.
    2. CHECK    (code) approvals recomputed from action_approvals (two different humans above $5,000),
                parameters agree with the approved row, kill switches re-read right before paying.
    3. PAY      Ledgerly refund with Idempotency-Key = the proposal's key. Ledgerly commits on its own.
    4. RECORD   (txn) execution succeeded + proposal executed + audit 'execute', in one transaction.

A crash after 3 and before 4 leaves an in_progress row whose lease expires. The next run re-claims it and pays
again with the SAME key; Ledgerly answers with the refund it already made (replayed=True), so the ledger shows
one refund and the record catches up. A crash before 3 is just a first try that never happened.
"""
from __future__ import annotations

import json
import os
import signal
import socket
from dataclasses import dataclass, field
from typing import Callable, Optional

import psycopg

from orchestrator.approval_gate import remaining_roles

from . import switches
from .ledgerly import LedgerlyError, LedgerlyPayments, Refund

ACTOR = "system:executor"
LEASE_SECONDS = 60
MAX_ATTEMPTS = 5              # retryable Ledgerly errors (503, timeout) before a person must look
BREAKER_THRESHOLD = 3         # consecutive retryable errors in one run trip the action type's kill switch
TWO_PERSON_CENTS = 500_000    # POL-010: above $5,000, two different humans; re-checked here, not trusted
CRASH_POINTS = ("after_claim", "after_provider_call")


@dataclass
class Outcome:
    action_id: int
    ticket_id: str
    status: str                       # executed | failed | blocked | retry
    detail: dict = field(default_factory=dict)


def _crash(point: str, wanted: Optional[str]) -> None:
    """Test hook: a real SIGKILL (no finally blocks, no rollback handlers), the same as a pod being killed."""
    if wanted == point:
        os.kill(os.getpid(), signal.SIGKILL)


class Executor:
    def __init__(self, conn: psycopg.Connection, provider: Optional[LedgerlyPayments] = None,
                 worker_id: Optional[str] = None, lease_seconds: int = LEASE_SECONDS,
                 crash_at: Optional[str] = None):
        if crash_at and crash_at not in CRASH_POINTS:
            raise ValueError(f"crash_at must be one of {CRASH_POINTS}")
        self.conn = conn
        self.provider = provider or LedgerlyPayments()
        self.worker = worker_id or f"{socket.gethostname()}:{os.getpid()}"
        self.lease = lease_seconds
        self.crash_at = crash_at
        self.handlers: dict[str, Callable[[dict], Refund]] = {"refund": self._refund}

    # ------------------------------------------------------------------------------------------------ main loop
    def run_once(self, action_id: Optional[int] = None, limit: int = 50) -> list[Outcome]:
        outcomes: list[Outcome] = []
        seen: list[int] = []
        streak = 0
        while len(outcomes) < limit:
            claimed = self._claim(action_id, seen)
            if claimed is None:
                break
            row, blocked = claimed
            seen.append(row["id"])
            if blocked:
                outcomes.append(Outcome(row["id"], row["ticket_id"], "blocked", blocked))
                continue
            out = self._execute(row)
            outcomes.append(out)
            streak = streak + 1 if out.status == "retry" else 0
            if streak >= BREAKER_THRESHOLD:
                reason = f"circuit breaker: {streak} Ledgerly errors in a row ({out.detail.get('error')})"
                switches.engage(self.conn, switches.scope_for(row["action_type"]), by=ACTOR, reason=reason)
                streak = 0
        return outcomes

    # -------------------------------------------------------------------------------------------------- 1. claim
    def _claim(self, action_id: Optional[int], seen: list[int]) -> Optional[tuple[dict, Optional[dict]]]:
        with self.conn.transaction():
            cur = self.conn.execute(f"""
                select pa.id, pa.ticket_id, pa.customer_id, pa.action_type, pa.params, pa.amount_cents, pa.currency,
                       pa.idempotency_key, pa.required_approver_roles, ae.attempts
                  from proposed_actions pa
                  left join action_executions ae on ae.proposed_action_id = pa.id
                 where pa.status = 'approved' and pa.action_type = any(%s) and not (pa.id = any(%s))
                   and (ae.proposed_action_id is null or (ae.status = 'in_progress' and ae.lease_until < now()))
                   {"and pa.id = %s" if action_id is not None else ""}
                 order by pa.decided_at, pa.id
                 limit 1
                 for update of pa skip locked""",
                [list(self.handlers), seen] + ([action_id] if action_id is not None else []))
            rec = cur.fetchone()
            if rec is None:
                return None
            row = dict(zip([c.name for c in cur.description], rec))
            block = switches.blocking(self.conn, row["action_type"])
            if block:
                self._audit_blocked(row, block, "claim")
                return row, block
            attempt = (row["attempts"] or 0) + 1
            if row["attempts"] is None:
                self.conn.execute("""insert into action_executions
                                       (proposed_action_id, idempotency_key, status, attempts, lease_owner, lease_until)
                                     values (%s, %s, 'in_progress', 1, %s, now() + make_interval(secs => %s))""",
                                  (row["id"], row["idempotency_key"], self.worker, self.lease))
            else:
                self.conn.execute("""update action_executions set attempts = attempts + 1, lease_owner = %s,
                                            lease_until = now() + make_interval(secs => %s)
                                      where proposed_action_id = %s""", (self.worker, self.lease, row["id"]))
            row["attempt"] = attempt
            self._audit(row, "execute_start", "ok", {"attempt": attempt, "resumed": attempt > 1,
                                                     "worker": self.worker, "idempotency_key": row["idempotency_key"]})
        return row, None

    # ---------------------------------------------------------------------------------------- 2-4. check, pay, record
    def _execute(self, row: dict) -> Outcome:
        reasons = self._precheck(row)
        if reasons:
            # On a resumed attempt an earlier one may already have paid: say "unknown", never "no".
            return self._finish_failed(row, "; ".join(reasons), money_moved=False if row["attempt"] == 1 else None)
        _crash("after_claim", self.crash_at)
        with self.conn.transaction():
            block = switches.blocking(self.conn, row["action_type"])  # pulled while we were checking?
            if block:
                self.conn.execute("update action_executions set lease_until = now() where proposed_action_id = %s",
                                  (row["id"],))
                self._audit_blocked(row, block, "before_payment")
        if block:
            return Outcome(row["id"], row["ticket_id"], "blocked", block)
        try:
            ref = self.handlers[row["action_type"]](row)
        except LedgerlyError as e:
            if not e.retryable:
                return self._finish_failed(row, str(e), money_moved=False)
            if row["attempt"] >= MAX_ATTEMPTS:
                return self._finish_failed(row, f"gave up after {row['attempt']} attempts: {e}", money_moved=None)
            with self.conn.transaction():
                self.conn.execute("""update action_executions set lease_until = now(), last_error = %s
                                      where proposed_action_id = %s""", (str(e), row["id"]))
                self._audit(row, "execute", "error", {"attempt": row["attempt"], "error": str(e), "retryable": True})
            return Outcome(row["id"], row["ticket_id"], "retry", {"error": str(e), "attempt": row["attempt"]})
        _crash("after_provider_call", self.crash_at)
        detail = {"attempt": row["attempt"], "provider_ref": ref.id, "charge_id": ref.charge_id,
                  "amount_cents": ref.amount_cents, "currency": ref.currency, "replayed": ref.replayed,
                  "idempotency_key": row["idempotency_key"]}
        with self.conn.transaction():
            self.conn.execute("""update action_executions set status = 'succeeded', provider_ref = %s, replayed = %s,
                                        finished_at = now(), lease_until = null
                                  where proposed_action_id = %s""", (ref.id, ref.replayed, row["id"]))
            self.conn.execute("update proposed_actions set status = 'executed', executed_at = now() where id = %s",
                              (row["id"],))
            self._audit(row, "execute", "ok", detail)
        return Outcome(row["id"], row["ticket_id"], "executed", detail)

    def _precheck(self, row: dict) -> list[str]:
        """Re-verify at the moment money moves. The approval gate already checked; this does not trust it."""
        reasons = []
        with self.conn.transaction():
            approvals = self.conn.execute("""select approver, approver_role from action_approvals
                                              where proposed_action_id = %s and decision = 'approve' order by id""",
                                          (row["id"],)).fetchall()
        unmet, used = remaining_roles(row["required_approver_roles"], [(a, r) for a, r in approvals])
        if unmet:
            reasons.append(f"approval incomplete: still needs {', '.join(unmet)}")
        humans = {a for a, _ in approvals if a.startswith("human:")}
        if (row["amount_cents"] or 0) > TWO_PERSON_CENTS and len(humans) < 2:
            reasons.append(f"POL-010: {row['amount_cents'] / 100:,.2f} needs two different human approvers, has {len(humans)}")
        p = row["params"] or {}
        if row["action_type"] == "refund":
            if not p.get("payment_id"):
                reasons.append("refund has no payment_id")
            if p.get("amount") is None or round(float(p["amount"]) * 100) != row["amount_cents"]:
                reasons.append("params.amount does not match the approved amount")
            if (p.get("currency") or "").lower() != (row["currency"] or "").lower():
                reasons.append("params.currency does not match the approved currency")
        return reasons

    def _refund(self, row: dict) -> Refund:
        p = row["params"]
        return self.provider.refund(charge_id=p["payment_id"], amount_cents=row["amount_cents"],
                                    currency=row["currency"], customer_id=row["customer_id"],
                                    idempotency_key=row["idempotency_key"])

    def _finish_failed(self, row: dict, error: str, money_moved: Optional[bool]) -> Outcome:
        with self.conn.transaction():
            self.conn.execute("""update action_executions set status = 'failed', last_error = %s, finished_at = now(),
                                        lease_until = null where proposed_action_id = %s""", (error, row["id"]))
            self.conn.execute("update proposed_actions set status = 'failed' where id = %s", (row["id"],))
            self._audit(row, "execute", "error", {"attempt": row.get("attempt"), "error": error, "final": True,
                                                  "money_moved": money_moved})
        return Outcome(row["id"], row["ticket_id"], "failed", {"error": error, "money_moved": money_moved})

    # ------------------------------------------------------------------------------------------------ audit trail
    def _audit(self, row: dict, step: str, outcome: str, detail: dict) -> None:
        self.conn.execute("""insert into audit_log (ticket_id, proposed_action_id, step, actor, outcome, cost_usd,
                                                    latency_ms, detail)
                             values (%s, %s, %s, %s, %s, 0, 0, %s)""",
                          (row["ticket_id"], row["id"], step, ACTOR, outcome, json.dumps(detail)))

    def _audit_blocked(self, row: dict, block: dict, where: str) -> None:
        """One 'blocked' row per action per switch, not one per poll: the trail stays readable."""
        last = self.conn.execute("""select step, outcome, detail->>'scope' from audit_log
                                     where proposed_action_id = %s order by id desc limit 1""", (row["id"],)).fetchone()
        if last == ("execute", "blocked", block["scope"]):
            return
        self._audit(row, "execute", "blocked", {"scope": block["scope"], "reason": block["reason"],
                                                "switched_by": block["changed_by"], "where": where})
