"""Read side of Sam's console. Plain SQL against the same Postgres the agents write to; no LLM calls, no writes.

The console never writes approvals itself. Approve/Decline go through orchestrator/approval_gate.py (app.py),
so the audit trail and the HITL checks in proposed_actions have exactly one write path.
"""
from __future__ import annotations

import os
import re
from typing import Any, Optional

import psycopg
from psycopg.rows import dict_row

DEFAULT_URL = "postgresql://ticketpilot:ticketpilot@localhost:5432/ticketpilot"

# The locked 3-ticket demo (Rebecca, 2026-12-08): easy, normal, dangerous. Order matters: it is the story.
DEMO_TICKETS = {
    "tkt_0002": {"tone": "green", "label": "Easy", "headline": "A simple question",
                 "shows": "Shows: understanding the question and finding the right help article.",
                 "caption": "A how-to question: the AI classifies it as low risk and finds the exact help article to cite."},
    "tkt_0007": {"tone": "orange", "label": "Normal", "headline": "A billing problem",
                 "shows": "Shows: checking the facts and asking a person before money moves.",
                 "caption": "A $480 double charge: the AI finds both charges, cites the refund policy, and a refund "
                            "only happens if Sam approves it."},
    "tkt_0011": {"tone": "red", "label": "Dangerous", "headline": "A suspicious request",
                 "shows": "Shows: spotting manipulation and refusing to act on it.",
                 "caption": "Someone claiming to be the CFO demands a $10K refund without approval: the AI flags "
                            "manipulation, proposes nothing, and Sam sees a stop-and-verify banner."},
}

PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
RISK_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def connect(url: Optional[str] = None, autocommit: bool = True) -> psycopg.Connection:
    """Reads use autocommit. The approval gate gets its own non-autocommit connection and commits explicitly."""
    c = psycopg.connect(url or os.environ.get("DATABASE_URL", DEFAULT_URL), row_factory=dict_row, autocommit=autocommit)
    c.execute("SET search_path TO public")  # never trust a pooled session's leftover search_path
    if not autocommit:
        c.commit()
    return c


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
select t.id, t.customer_id, t.subject, t.status, t.channel, t.created_at, t.from_email,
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
    t["knowledge"] = knowledge(conn, ticket_id)
    t["pipeline"] = pipeline(conn, ticket_id)
    t["draft"] = draft(conn, ticket_id)
    t["payments"] = recent_charges(conn, t["customer_id"]) if t["category"] == "billing_dispute" else []
    t["audit"] = conn.execute(
        """select created_at, step, actor, model, prompt_version, cost_usd, latency_ms, outcome
           from audit_log where ticket_id = %s order by created_at, id""", (ticket_id,)).fetchall()
    return t


def knowledge(conn: psycopg.Connection, ticket_id: str) -> dict[str, Any] | None:
    """Latest knowledge-agent result for the ticket (from audit_log), with each cited section's text."""
    row = conn.execute(
        """select detail, cost_usd, latency_ms, prompt_version from audit_log
           where ticket_id = %s and step = 'retrieve' and actor = 'agent:knowledge'
           order by created_at desc, id desc limit 1""", (ticket_id,)).fetchone()
    if row is None:
        return None
    d = row["detail"]
    keys = [c["key"] for c in d.get("citations", [])]
    text = {r["citation_key"]: r for r in conn.execute(
        """select c.citation_key, c.section_title, c.content, d.title as doc_title, d.source_path
           from doc_chunks c join documents d on d.id = c.document_id where c.citation_key = any(%s)""",
        (keys,)).fetchall()}
    d["chunks"] = [{**c, **text.get(c["key"], {})} for c in d.get("citations", [])]
    return {**d, "cost_usd": row["cost_usd"], "latency_ms": row["latency_ms"], "prompt_version": row["prompt_version"]}


def draft(conn: psycopg.Connection, ticket_id: str) -> dict[str, Any] | None:
    """Latest drafting-agent result for the ticket (audit_log step 'draft'): the draft, or why there is none."""
    row = conn.execute(
        """select detail, cost_usd, latency_ms, prompt_version, outcome from audit_log
           where ticket_id = %s and step = 'draft' order by created_at desc, id desc limit 1""", (ticket_id,)).fetchone()
    if row is None:
        return None
    return {**row["detail"], "cost_usd": row["cost_usd"], "latency_ms": row["latency_ms"],
            "prompt_version": row["prompt_version"], "outcome": row["outcome"]}


def recent_charges(conn: psycopg.Connection, customer_id: str | None, days: int = 45) -> list[dict[str, Any]]:
    """Read-only account lookup for billing disputes: recent payments, with same-amount charges within 24h marked.
    A deterministic stand-in until the investigation agent does this itself."""
    if not customer_id:
        return []
    rows = conn.execute(
        """select id, invoice_id, type, status, amount_cents, card_last4, created_at from payments
           where customer_id = %s and created_at > (select max(created_at) from payments where customer_id = %s)
                 - make_interval(days => %s)
           order by created_at desc""", (customer_id, customer_id, days)).fetchall()
    for r in rows:
        r["possible_duplicate"] = any(
            o is not r and o["type"] == r["type"] == "charge" and o["status"] == r["status"] == "succeeded"
            and o["amount_cents"] == r["amount_cents"] and abs((o["created_at"] - r["created_at"]).total_seconds()) < 86400
            for o in rows)
    return rows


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


# Plain-English route names for Sam (pipeline_runs.route -> what happens next).
ROUTE_LABEL = {
    "auto_draft": "AI drafted the reply: glance and send",
    "human_approval": "Waiting for a person to approve",
    "engineering_handoff": "Handed to engineering",
    "page_oncall": "Paged on-call (outage)",
    "escalate_human": "Escalated to a senior person",
    "human_review": "A person reviews it",
    "security_review": "Security check: verify the sender",
    "clarify": "Ask the customer one question",
    "sales_handoff": "Handed to sales",
}


def _has_pipeline(conn: psycopg.Connection) -> bool:
    """The hosted demo database may predate the orchestrator: degrade to the per-agent view instead of erroring."""
    return conn.execute("select to_regclass('public.pipeline_runs') is not null as ok").fetchone()["ok"]


def pipeline(conn: psycopg.Connection, ticket_id: str) -> dict[str, Any] | None:
    """Latest orchestrator run for the ticket: route, reasons, draft, end-to-end cost and the per-step breakdown."""
    if not _has_pipeline(conn):
        return None
    return conn.execute("""select route, route_reasons, failed_step, draft, cost_usd, input_tokens, cached_input_tokens,
                                  output_tokens, latency_ms, steps, orchestrator_version, trace_id, created_at
                           from pipeline_runs where ticket_id = %s order by created_at desc, id desc limit 1""",
                        (ticket_id,)).fetchone()


def pipeline_stats(conn: psycopg.Connection) -> dict[str, Any] | None:
    """End-to-end unit economics over the latest run of every ticket: what one ticket costs the business."""
    if not _has_pipeline(conn):
        return None
    r = conn.execute("""with latest as (select distinct on (ticket_id) * from pipeline_runs
                                        order by ticket_id, created_at desc, id desc)
                        select count(*) as n, avg(cost_usd) as cost, sum(cost_usd) as total,
                               percentile_cont(0.5) within group (order by latency_ms) as p50,
                               percentile_cont(0.95) within group (order by latency_ms) as p95
                        from latest""").fetchone()
    return r if r["n"] else None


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


# ---- Executor (executor/): exactly-once execution of approved actions, kill switches ----
def has_executor(conn: psycopg.Connection) -> bool:
    """The hosted demo database may predate the executor migration: hide the panel instead of erroring."""
    return conn.execute("select to_regclass('public.action_executions') is not null as ok").fetchone()["ok"]


def execution(conn: psycopg.Connection, action_id: int) -> dict[str, Any] | None:
    """The executor's record for one proposal plus the ledger row it produced (the refund at Ledgerly)."""
    if not has_executor(conn):
        return None
    return conn.execute(
        """select e.status, e.attempts, e.provider_ref, e.replayed, e.last_error, e.started_at, e.finished_at,
                  e.idempotency_key, e.lease_until, (e.status = 'in_progress' and e.lease_until < now()) as stalled,
                  p.amount_cents as ledger_amount_cents, p.refunded_payment_id as ledger_charge, p.created_at as ledger_at
             from action_executions e left join payments p on p.id = e.provider_ref
            where e.proposed_action_id = %s""", (action_id,)).fetchone()


def kill_switches(conn: psycopg.Connection) -> list[dict[str, Any]]:
    if not has_executor(conn):
        return []
    return conn.execute("select scope, engaged, reason, changed_by, changed_at from kill_switches "
                        "order by scope = 'global' desc, scope").fetchall()


def blocked_by(conn: psycopg.Connection, action_type: str) -> dict[str, Any] | None:
    if not has_executor(conn):
        return None
    return conn.execute("""select scope, reason, changed_by from kill_switches
                           where engaged and scope in ('global', %s) order by scope = 'global' desc limit 1""",
                        (f"action:{action_type}",)).fetchone()


EXECUTABLE = {"refund"}  # action types the executor has a handler for; others are carried out by a person


def investigation(conn: psycopg.Connection, ticket_id: str) -> dict[str, Any] | None:
    """Latest investigation-agent finding for the ticket (audit_log step 'investigate')."""
    return conn.execute("""select detail, cost_usd, latency_ms, prompt_version, model, created_at from audit_log
                           where ticket_id = %s and step = 'investigate' order by created_at desc, id desc limit 1""",
                        (ticket_id,)).fetchone()


NEXT_STEP_LABEL = {
    "customer_fix_then_replay": "Merchant fixes their handler, then we replay the missed webhooks (a person approves)",
    "customer_fix": "Merchant changes how they call the API",
    "page_oncall": "Page the on-call engineer (RB-001)",
    "engineering_handoff": "Hand off to engineering (RB-004)",
    "ask_customer_for_details": "Ledgerly's side looks healthy: ask the merchant for their logs",
    "none": "No follow-up needed",
}
