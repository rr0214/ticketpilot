"""Persist one action-agent run: pending proposed_actions rows plus one audit_log row, in one transaction.

Idempotent: the idempotency key is unique, so re-running the agent on the same ticket (a retry, a replayed
queue message) can never create a second refund proposal.
"""
from __future__ import annotations

import json
from typing import Optional

import psycopg

from shared.audit import log_step

from .agent import ActionResult


def save(conn: psycopg.Connection, ticket_id: str, customer_id: Optional[str], r: ActionResult,
         risk_tier: str, triage_result_id: Optional[int] = None) -> list[int]:
    ids: list[int] = []
    version = f"{r.prompt_version}@{r.prompt_sha}"
    d = r.decision
    with conn.transaction():
        for p in d.proposals:
            row = conn.execute(
                """insert into proposed_actions
                     (ticket_id, customer_id, action_type, params, amount_cents, currency, risk_tier, rationale,
                      evidence, proposed_by, idempotency_key, required_approver_roles, policy_citations,
                      precondition, triage_result_id)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   on conflict (idempotency_key) do nothing
                   returning id""",
                (ticket_id, customer_id, p.tool, json.dumps(p.args.model_dump(exclude_none=True)), p.amount_cents,
                 (p.args.currency or "").lower() or None, risk_tier, p.rationale, json.dumps(p.evidence_ids),
                 f"agent:action@{version}", p.idempotency_key, p.required_approver_roles, p.policy_citations,
                 p.args.precondition, triage_result_id),
            ).fetchone()
            if row:
                ids.append(row[0])
        outcome = ("error" if r.error else "blocked" if d.rejected or (d.gate_reasons and not d.proposals)
                   else "escalated" if d.decision in ("escalate", "need_more_evidence", "clarify") else "ok")
        log_step(conn, ticket_id=ticket_id, step="propose", actor="agent:action", model=r.model if r.model_called else None,
                 prompt_version=version, usage=r.usage, cost_usd=r.cost_usd, latency_ms=r.latency_ms, outcome=outcome,
                 proposed_action_id=ids[0] if len(ids) == 1 else None,
                 detail={"decision": d.decision, "proposed_action_ids": ids, "gate_reasons": d.gate_reasons,
                         "rejected": [x.model_dump() for x in d.rejected], "model_called": r.model_called,
                         "pii_redacted": r.pii_redacted, "trace_id": r.trace_id, "error": r.error})
    return ids
