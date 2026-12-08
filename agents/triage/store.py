"""Persist one triage run: a triage_results row plus its audit_log row, in one transaction."""
from __future__ import annotations

import json

import psycopg

from shared.audit import log_step

from .agent import TriageResult


def save(conn: psycopg.Connection, ticket_id: str, r: TriageResult) -> int | None:
    """Returns the triage_results id, or None if triage failed (the failure is still audited)."""
    triage_id = None
    version = f"{r.prompt_version}@{r.prompt_sha}"
    with conn.transaction():
        if r.decision is not None:
            d = r.decision
            triage_id = conn.execute(
                """insert into triage_results
                     (ticket_id, category, risk_tier, priority, injection_flag, confidence, entities, model,
                      prompt_version, urgency, social_engineering_flag, secondary_intents, needs_human_review,
                      guardrail_overrides, rationale, raw_output)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                (ticket_id, d.category, d.risk_tier, d.priority, d.injection_flag, round(d.confidence, 3),
                 json.dumps(d.entities.model_dump()), r.model, version, d.urgency, d.social_engineering_flag,
                 d.secondary_intents, d.needs_human_review, d.guardrail_overrides, d.rationale,
                 json.dumps(r.raw.model_dump()) if r.raw else None),
            ).fetchone()[0]
        outcome = "error" if r.error else ("escalated" if r.decision.needs_human_review else "ok")
        log_step(conn, ticket_id=ticket_id, step="triage", actor="agent:triage", model=r.model,
                 prompt_version=version, usage=r.usage, cost_usd=r.cost_usd, latency_ms=r.latency_ms,
                 outcome=outcome,
                 detail={"triage_result_id": triage_id, "error": r.error, "trace_id": r.trace_id,
                         "guardrail_overrides": r.decision.guardrail_overrides if r.decision else []})
    return triage_id
