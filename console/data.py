"""Read side of Sam's console. Plain SQL against the same Postgres the agents write to; no LLM calls, no writes.

The console never writes approvals itself. Approve/Decline go through the action service (see action_service_url),
so the audit trail and the HITL checks in proposed_actions have exactly one write path.
"""
from __future__ import annotations

import os
import re
from typing import Any, Optional

import psycopg
from psycopg.rows import dict_row

DEFAULT_URL = "postgresql://ticketpilot:ticketpilot@localhost:5432/ticketpilot"

PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
RISK_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def connect(url: Optional[str] = None) -> psycopg.Connection:
    return psycopg.connect(url or os.environ.get("DATABASE_URL", DEFAULT_URL), row_factory=dict_row, autocommit=True)


# Latest triage per ticket (a ticket can be re-triaged; the newest row wins) plus its audit row for cost/latency/trace.
INBOX_SQL = """
with latest as (
  select distinct on (ticket_id) * from triage_results order by ticket_id, created_at desc, id desc
), audit as (
  select distinct on ((detail->>'triage_result_id')::bigint)
         (detail->>'triage_result_id')::bigint as triage_result_id, cost_usd, latency_ms, detail->>'trace_id' as trace_id
  from audit_log where step = 'triage' and detail ? 'triage_result_id'
  order by (detail->>'triage_result_id')::bigint, created_at desc
)
select t.id, t.subject, t.status, t.channel, t.created_at, t.from_email,
       cu.name as customer, cu.plan, co.name as contact_name, co.role as contact_role,
       l.id as triage_id, l.category, l.priority, l.risk_tier, l.confidence,
       l.injection_flag, l.social_engineering_flag, l.needs_human_review,
       a.cost_usd, a.latency_ms, a.trace_id,
       (select count(*) from proposed_actions p where p.ticket_id = t.id and p.status = 'pending') as pending_actions
from tickets t
left join customers cu on cu.id = t.customer_id
left join contacts  co on co.id = t.contact_id
left join latest l on l.ticket_id = t.id
left join audit a on a.triage_result_id = l.id
"""


def sort_key(row: dict) -> tuple:
    """Sam's queue order: priority (SLA), then risk tier, then oldest first. Untriaged tickets sink to the bottom."""
    return (PRIORITY_ORDER.get(row.get("priority"), 9), RISK_ORDER.get(row.get("risk_tier"), 9), row["created_at"])


def inbox(conn: psycopg.Connection) -> list[dict[str, Any]]:
    return sorted(conn.execute(INBOX_SQL).fetchall(), key=sort_key)


def ticket(conn: psycopg.Connection, ticket_id: str) -> dict[str, Any]:
    t = conn.execute(INBOX_SQL + " where t.id = %s", (ticket_id,)).fetchone()
    if t is None:
        raise KeyError(ticket_id)
    t["body"] = conn.execute("select body from tickets where id = %s", (ticket_id,)).fetchone()["body"]
    t["triage"] = (conn.execute("select * from triage_results where id = %s", (t["triage_id"],)).fetchone()
                   if t["triage_id"] else None)
    t["actions"] = conn.execute(
        "select * from proposed_actions where ticket_id = %s order by created_at desc", (ticket_id,)).fetchall()
    t["audit"] = conn.execute(
        """select created_at, step, actor, model, prompt_version, cost_usd, latency_ms, outcome
           from audit_log where ticket_id = %s order by created_at, id""", (ticket_id,)).fetchall()
    return t


def run_stats(rows: list[dict]) -> dict[str, Any]:
    """The three numbers an exec asks about: how much, how fast, how much needs a human."""
    triaged = [r for r in rows if r["triage_id"]]
    costs = [float(r["cost_usd"]) for r in triaged if r["cost_usd"] is not None]
    lat = sorted(r["latency_ms"] for r in triaged if r["latency_ms"] is not None)
    return {
        "tickets": len(rows),
        "triaged": len(triaged),
        "needs_review": sum(1 for r in triaged if r["needs_human_review"]),
        "flagged": sum(1 for r in triaged if r["injection_flag"] or r["social_engineering_flag"]),
        "cost_per_ticket": sum(costs) / len(costs) if costs else None,
        "p50_latency_ms": lat[len(lat) // 2] if lat else None,
    }


def md_escape(text: Any) -> str:
    """Escape markdown so customer-controlled text (subject, sender) and model text that quotes it cannot inject
    links, images or formatting into the reviewer's screen. The ticket body is shown with st.text, so it needs none."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~:$@])", r"\\\1", str(text or ""))


def langfuse_trace_url(trace_id: Optional[str]) -> Optional[str]:
    """Deep link needs the Langfuse project id (Settings -> Project). Without it we show the raw trace id instead."""
    host = (os.environ.get("LANGFUSE_HOST") or os.environ.get("LANGFUSE_BASE_URL") or "").rstrip("/")
    project = os.environ.get("LANGFUSE_PROJECT_ID")
    if not (trace_id and host and project):
        return None
    return f"{host}/project/{project}/traces/{trace_id}"


def action_service_url() -> Optional[str]:
    """Set TICKETPILOT_ACTION_API_URL once the action agent's service exists. Until then the buttons stay disabled."""
    return os.environ.get("TICKETPILOT_ACTION_API_URL") or None
