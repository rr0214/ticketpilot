"""Persist one PipelineRun in ONE transaction: each agent's own rows (triage_results, proposed_actions, audit_log via
the agents' store.py), the knowledge and draft audit rows, the route decision, the pipeline_runs summary, and the
ticket's status, priority and SLA. Either all of it lands or none of it does, so Sam never sees a proposal without
its route, or a route without its triage.
"""
from __future__ import annotations

import json
from typing import Optional

import psycopg

from shared.audit import log_step
from shared.llm import Usage

from . import bug_handoff
from .pipeline import VERSION, PipelineRun
from .routes import ticket_status

STEP_ORDER = {"triage": 0, "retrieve": 1, "propose": 2, "investigate": 3, "draft": 4}


def save(conn: psycopg.Connection, run: PipelineRun) -> int:
    from agents.action.store import save as save_action
    from agents.triage.store import save as save_triage

    t = run.ticket
    triage_id: Optional[int] = None
    action_ids: list[int] = []
    with conn.transaction():
        if run.triage is not None and not isinstance(run.triage, Exception):
            triage_id = save_triage(conn, t.ticket_id, run.triage)
        k = run.knowledge
        if k is not None and not isinstance(k, Exception):
            a = k.answer
            log_step(conn, ticket_id=t.ticket_id, step="retrieve", actor="agent:knowledge", model=k.model,
                     prompt_version=f"{k.prompt_version}@{k.prompt_sha}", usage=k.usage, cost_usd=k.cost_usd,
                     latency_ms=int(k.latency_ms.get("total", 0)),
                     outcome="error" if k.error else ("escalated" if a.outcome == "dont_know" else "ok"),
                     detail={"outcome": a.outcome, "reason": a.reason, "missing": a.missing,
                             "citations": [{"key": c.citation_key, "relevance": c.relevance, "audience": c.audience}
                                           for c in a.chunks], "trace_id": k.trace_id, "error": k.error})
        if run.action is not None and not isinstance(run.action, Exception):
            d = run.triage.decision
            action_ids = save_action(conn, t.ticket_id, t.customer_id, run.action, d.risk_tier, triage_id)
        inv = run.investigation
        if inv is not None and inv.status != "not_built":
            f = getattr(inv, "finding", None)
            end = getattr(inv, "end_label", None)
            log_step(conn, ticket_id=t.ticket_id, step="investigate", actor="agent:investigation", model=inv.model,
                     prompt_version=(f"{inv.prompt_version}@{inv.prompt_sha}" if getattr(inv, "prompt_version", "")
                                     else None),
                     usage=inv.usage, cost_usd=inv.cost_usd, latency_ms=inv.latency_ms,
                     outcome={"found": "ok", "blocked": "blocked", "error": "error"}.get(inv.status, "escalated"),
                     # Sam's view of the loop: the cause or "I don't know", the records behind it, every lookup made.
                     detail={"status": inv.status, "end_label": end.as_dict() if end else None,
                             "waiting_on": (f.waiting_on or None) if f else None,
                             "waiting_kind": getattr(inv, "waiting_kind", None), "stop": getattr(inv, "stop", None),
                             "root_cause": inv.root_cause, "evidence": [e.model_dump() for e in f.evidence] if f else [],
                             "what_is_missing": f.what_is_missing if f else None,
                             "next_step_owner": f.next_step_owner if f else None,
                             "injection_suspected": f.injection_suspected if f else None,
                             "waiting_status": getattr(inv, "waiting_status", None),
                             # One timestamped result per lookup, tied to this ticket: what was read, where, when, what it said.
                             "lookups": [{"tool": lk.tool, "args": lk.args, "ok": lk.ok, "source": lk.source, "at": lk.at,
                                          "result": lk.summary}
                                         for lk in getattr(inv, "lookups", [])],
                             "steps_used": inv.steps_used, "turns": getattr(inv, "turns", None),
                             "verifier_flags": getattr(inv, "verifier_flags", []),
                             "trace_id": getattr(inv, "trace_id", None), "error": inv.error})
        dr = run.draft
        if dr is not None:
            log_step(conn, ticket_id=t.ticket_id, step="draft", actor="agent:drafting",
                     model=dr.model if getattr(dr, "model_called", True) else None,
                     prompt_version=f"{dr.prompt_version}@{dr.prompt_sha}", usage=dr.usage, cost_usd=dr.cost_usd,
                     latency_ms=dr.latency_ms,
                     outcome="error" if dr.error else ("blocked" if getattr(dr, "blocked", False) else "ok"),
                     # Same detail shape the drafting agent's own console reader expects (agreed 2026-12-09).
                     detail={"draft": dr.draft.model_dump() if dr.draft is not None else None,
                             "blocked": getattr(dr, "blocked", False),
                             "skipped_reason": getattr(dr, "skipped_reason", None),
                             "model_called": getattr(dr, "model_called", True), "trace_id": dr.trace_id,
                             "error": dr.error})
        else:
            # No drafting call: still record why, so Sam's draft panel says "verify the sender" instead of "not drafted".
            d = getattr(run.triage, "decision", None)
            why = ("flagged by triage: prompt injection or social engineering"
                   if d is not None and (d.injection_flag or d.social_engineering_flag)
                   else f"{run.failed_step} failed: a person writes this reply" if run.failed_step
                   else "outage: on-call answers the customer" if run.route == "page_oncall"
                   else f"route {run.route}: a person writes this reply")
            log_step(conn, ticket_id=t.ticket_id, step="draft", actor="agent:drafting", model=None,
                     prompt_version=None, usage=Usage(), cost_usd=0.0, latency_ms=0,
                     outcome="blocked" if why.startswith("flagged") else "escalated",
                     detail={"draft": None, "blocked": False, "skipped_reason": why, "model_called": False,
                             "trace_id": run.trace_id, "error": None})
        steps = sorted((s.as_dict() for s in run.steps), key=lambda s: STEP_ORDER.get(s["step"], 9))
        tok = run.tokens()
        log_step(conn, ticket_id=t.ticket_id, step="route", actor="system:orchestrator", model=None,
                 prompt_version=VERSION, usage=Usage(), cost_usd=0.0, latency_ms=run.latency_ms,
                 outcome="error" if run.failed_step else ("ok" if run.route in ("auto_draft", "human_approval")
                                                          else "escalated"),
                 detail={"route": run.route, "reasons": run.route_reasons, "failed_step": run.failed_step,
                         "total_cost_usd": round(run.cost_usd, 6), "trace_id": run.trace_id})
        run_id = conn.execute(
            """insert into pipeline_runs (ticket_id, route, route_reasons, failed_step, triage_result_id,
                 proposed_action_ids, draft, cost_usd, input_tokens, cached_input_tokens, output_tokens, latency_ms,
                 steps, orchestrator_version, trace_id)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
            (t.ticket_id, run.route, run.route_reasons, run.failed_step, triage_id, action_ids,
             json.dumps(dr.draft.model_dump()) if dr is not None and dr.draft is not None else None,
             round(run.cost_usd, 6), tok["input"], tok["cached_input"], tok["output"], run.latency_ms,
             json.dumps(steps), VERSION, run.trace_id)).fetchone()[0]
        status = ticket_status(run.route, len(action_ids), dr is not None and dr.draft is not None)
        if run.triage is not None and getattr(run.triage, "decision", None) is not None:
            conn.execute(
                """update tickets t set status=%s, priority=%s,
                     sla_due_at = t.created_at + make_interval(mins => s.first_response_minutes)
                   from sla_policies s where s.priority=%s and t.id=%s""",
                (status, run.triage.decision.priority, run.triage.decision.priority, t.ticket_id))
        else:
            conn.execute("update tickets set status='escalated' where id=%s", (t.ticket_id,))
        bug_handoff.record(conn, run)   # is it our bug, and is it already logged? Code only, $0
    return run_id
