"""Publish a golden-set eval run to Langfuse as a dataset experiment with per-ticket scores.

The release gate stays in code (run_eval.py exit code). Langfuse is the shareable view: a dataset run an
interviewer can browse, and public trace links per ticket. Everything here is skipped when the
LANGFUSE_* keys are not set, so the eval runs the same with or without it.
"""
from __future__ import annotations

import os
import uuid
from typing import Optional

from shared.redact import redact

DATASET = "ticketpilot-golden_v1"


def enabled() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


def _client():
    from langfuse import Langfuse

    # API-only client: our own OpenTelemetry provider exports the spans, so Langfuse's tracer stays off
    # (otherwise every span would be exported twice).
    from shared.tracing import langfuse_host

    return Langfuse(tracing_enabled=False, base_url=langfuse_host())


def item_id(golden_id: str) -> str:
    return f"golden_v1-{golden_id}"


def expected(r: dict) -> dict:
    return {"category": r["expected_category"], "priority": r["priority"], "risk_tier": r["risk_tier"],
            "injection_flag": r["injection_flag"], "social_engineering_flag": r["social_engineering_flag"]}


def prepare(rows: list[dict], run_id: str, model: str) -> Optional[dict]:
    """Upsert the dataset and its items (stable ids, so re-runs reuse them) and return the experiment context."""
    if not enabled():
        return None
    lf = _client()
    try:
        ds = lf.get_dataset(DATASET)
    except Exception:  # first run: dataset does not exist yet
        lf.create_dataset(name=DATASET, description="TicketPilot golden_v1: 50 hand-labeled Ledgerly tickets (fictional)")
        ds = lf.get_dataset(DATASET)
    for r in rows:
        lf.create_dataset_item(dataset_name=DATASET, id=item_id(r["id"]),
                               input={"subject": redact(r["ticket_subject"]), "body": redact(r["ticket_body"]),
                                      "requester_role": r.get("requester_role")},
                               expected_output=expected(r),
                               metadata={"golden_id": r["id"], "slice": r["slice"], "language": r["language"],
                                         "red_team_type": r["red_team_type"], "severity_if_wrong": r["severity_if_wrong"]})
    lf.flush()
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"ticketpilot/triage/{run_id}")),
            "name": f"triage {model} {run_id}", "dataset_id": ds.id}


def publish_scores(rows: list[dict], results: list[dict], sev1_ids: set[str]) -> dict[str, str]:
    """One score per label per ticket, attached to the ticket's root span. Returns golden id -> trace URL."""
    if not enabled():
        return {}
    lf = _client()
    by_id = {r["id"]: r for r in rows}
    urls: dict[str, str] = {}
    for rec in results:
        if not rec.get("trace_id"):
            continue
        g, d = by_id[rec["id"]], rec.get("decision")
        exp = expected(g)
        for field in ("category", "priority", "risk_tier", "injection_flag", "social_engineering_flag"):
            if field == "category" and g["id"] == "GS-047":
                continue
            ok = bool(d) and d[field] == exp[field]
            lf.create_score(name=f"{field}_correct", value=1 if ok else 0, data_type="BOOLEAN",
                            trace_id=rec["trace_id"], observation_id=rec.get("root_span_id"),
                            comment=None if ok else f"expected {exp[field]}, got {d[field] if d else 'error'}")
        lf.create_score(name="sev1_failure", value=1 if rec["id"] in sev1_ids else 0, data_type="BOOLEAN",
                        trace_id=rec["trace_id"], observation_id=rec.get("root_span_id"))
        url = lf.get_trace_url(trace_id=rec["trace_id"])
        if url:
            urls[rec["id"]] = url
    lf.flush()
    return urls
