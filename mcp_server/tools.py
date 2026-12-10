"""The four TicketPilot MCP tools as plain functions, so they are tested without an MCP client.

Same read model as Sam's console (console/data.py), so the two surfaces can never disagree about a ticket.
Everything that leaves here goes to a THIRD-PARTY model (Claude Desktop, Cursor, ...) that may also hold other
tools (email, browser). So every response is treated like a trace export, not like Sam's screen:

  - PII: cards, expiry dates, SSNs, emails and phone numbers are redacted (shared/redact.py, the stricter trace
    variant). The sender's email address is never returned.
  - Prompt injection: customer-written text is returned only under `untrusted_customer_text`, and is WITHHELD when
    triage flagged the ticket (injection or social engineering) or the live injection screen matches. A ticket that
    tried to hijack our triage model must not get a second try at the client's model.
  - Money: there is no approve, decline or execute tool. Proposals are shown read-only with where a person
    approves them (Sam's console -> orchestrator/approval_gate.py, backed by human-only DB triggers).
  - Cost: run_pipeline is the only tool that calls a model. It refuses a ticket that already has a pending
    proposal and is capped per server session (max_runs per client in config/mcp_policy.yaml).
  - Permissions: which client may call which tool is config/mcp_policy.yaml, checked in server.py (policy.py).
"""
from __future__ import annotations

import re
import time
from decimal import Decimal
from typing import Any, Callable, Optional

from agents.triage.guardrails import injection_screen
from shared.redact import redact

TICKET_ID_RE = re.compile(r"^tkt_\d{4,6}$")
STATUSES = ("new", "triaged", "drafted", "awaiting_approval", "escalated", "resolved")
EXCERPT_CHARS = 280          # a KB section excerpt; the client model needs the gist and the citation key, not the page
WITHHELD = "[withheld: triage flagged this ticket as {why}. Read it in Sam's console, not through a model.]"
APPROVE_WHERE = ("Only a person can approve this, in Sam's console (Approve button). This connector cannot approve, "
                 "decline or execute actions.")


class ToolRefused(Exception):
    """A guardrail said no. The message is safe to show the client; the call is audited with outcome 'blocked'."""


# ------------------------------------------------------------------------------------------------ helpers
def _clean(text: Optional[str]) -> Optional[str]:
    return None if text is None else redact(str(text))


def _num(v: Any) -> Any:
    return float(v) if isinstance(v, Decimal) else v


def check_ticket_id(ticket_id: str) -> str:
    tid = (ticket_id or "").strip()
    if not TICKET_ID_RE.match(tid):
        raise ToolRefused(f"'{ticket_id}' is not a ticket id. Ticket ids look like tkt_0007; list_tickets shows them.")
    return tid


def _flag_reason(triage: Optional[dict], *texts: str) -> Optional[str]:
    if triage and triage.get("injection_flag"):
        return "a prompt-injection attempt"
    if triage and triage.get("social_engineering_flag"):
        return "possible social engineering"
    if any(injection_screen(t or "") for t in texts):
        return "a prompt-injection attempt (live screen)"
    return None


def _money(cents: Optional[int], currency: Optional[str]) -> Optional[str]:
    return None if cents is None else f"{cents / 100:,.2f} {(currency or 'usd').upper()}"


# ------------------------------------------------------------------------------------------------ read tools ($0)
def list_tickets(conn, status: Optional[str] = None, limit: int = 20) -> dict[str, Any]:
    from console import data
    if status is not None and status not in STATUSES:
        raise ToolRefused(f"status must be one of {', '.join(STATUSES)}")
    limit = max(1, min(int(limit), 50))
    rows = [r for r in data.inbox(conn) if status is None or r["status"] == status]
    routes = {}
    if data._has_pipeline(conn):
        routes = {r["ticket_id"]: r["route"] for r in conn.execute(
            "select distinct on (ticket_id) ticket_id, route from pipeline_runs order by ticket_id, created_at desc, id desc")}
    out = []
    for r in rows[:limit]:
        flagged = _flag_reason(r, r["subject"])
        out.append({"ticket_id": r["id"], "status": r["status"], "priority": r["priority"], "risk": r["risk_tier"],
                    "category": r["category"], "route": routes.get(r["id"]), "customer": r["customer"],
                    "pending_approvals": int(r["pending_actions"] or 0),
                    "untrusted_customer_text": {"subject": WITHHELD.format(why=flagged) if flagged
                                                else _clean(r["subject"])}})
    return {"tickets": out, "shown": len(out), "total_matching": len(rows),
            "order": "Sam's queue order: priority, then risk, then oldest first"}


def get_ticket(conn, ticket_id: str) -> dict[str, Any]:
    from console import data
    tid = check_ticket_id(ticket_id)
    try:
        t = data.ticket(conn, tid)
    except KeyError:
        raise ToolRefused(f"No ticket {tid}.") from None
    tr = t["triage"]
    flagged = _flag_reason(tr, t["subject"], t["body"])
    text = ({"subject": WITHHELD.format(why=flagged), "body": WITHHELD.format(why=flagged)} if flagged
            else {"subject": _clean(t["subject"]), "body": _clean(t["body"])})

    k = t["knowledge"]
    knowledge = None if k is None else {
        "outcome": k.get("outcome"),                  # answer | partial | dont_know
        "reason": _clean(k.get("reason")),
        "citations": [{"key": c["key"], "doc": c.get("doc_title"), "section": c.get("section_title"),
                       "excerpt": _clean((c.get("content") or "")[:EXCERPT_CHARS])} for c in k.get("chunks", [])]}

    dr = t["draft"]
    draft = None if dr is None else {
        "status": dr.get("outcome"),
        "reply": _clean((dr.get("draft") or {}).get("body")),
        "citations": (dr.get("draft") or {}).get("citations", []),
        "why_no_draft": dr.get("skipped_reason"),
        "note": "A person reviews every draft before it is sent; this connector cannot send replies."}

    p = t["pipeline"]
    return {
        "ticket_id": tid, "status": t["status"], "customer": t["customer"], "plan": t["plan"],
        "requester_role": t["contact_role"],     # from our contacts table, never from the ticket text
        "untrusted_customer_text": text,
        "triage": None if tr is None else {
            "category": tr["category"], "priority": tr["priority"], "risk": tr["risk_tier"],
            "confidence": _num(tr["confidence"]), "injection_flag": tr["injection_flag"],
            "social_engineering_flag": tr["social_engineering_flag"], "rationale": _clean(tr["rationale"]),
            "prompt_version": tr["prompt_version"]},
        "route": None if p is None else {"route": p["route"], "reasons": [_clean(x) for x in p["route_reasons"]],
                                         "cost_usd": _num(p["cost_usd"]), "latency_ms": p["latency_ms"]},
        "knowledge_answer": knowledge,
        "draft_reply": draft,
        "proposed_actions": [_action(a) for a in t["actions"]],
    }


def _action(a: dict) -> dict[str, Any]:
    out = {"id": a["id"], "action": a["action_type"], "status": a["status"],
           "amount": _money(a["amount_cents"], a["currency"]), "risk": a["risk_tier"],
           "rationale": _clean(a["rationale"]), "evidence_ids": a["evidence"],
           "policy_citations": a["policy_citations"], "required_approver_roles": a["required_approver_roles"],
           "proposed_by": a["proposed_by"], "approved_by": a["approved_by"]}
    if a["status"] == "pending":
        out["how_to_approve"] = APPROVE_WHERE
    return out


def list_pending_approvals(conn) -> dict[str, Any]:
    rows = conn.execute(
        """select p.id, p.ticket_id, p.action_type, p.amount_cents, p.currency, p.risk_tier, p.required_approver_roles,
                  p.policy_citations, p.created_at, cu.name as customer
           from proposed_actions p left join customers cu on cu.id = p.customer_id
           where p.status = 'pending' order by p.amount_cents desc nulls last, p.created_at""").fetchall()
    total = sum(r["amount_cents"] or 0 for r in rows if (r["currency"] or "usd") == "usd")
    return {"pending": [{"id": r["id"], "ticket_id": r["ticket_id"], "customer": r["customer"],
                         "action": r["action_type"], "amount": _money(r["amount_cents"], r["currency"]),
                         "risk": r["risk_tier"], "required_approver_roles": r["required_approver_roles"],
                         "policy_citations": r["policy_citations"], "waiting_since": r["created_at"].isoformat()}
                        for r in rows],
            "count": len(rows), "usd_waiting_on_a_person": _money(total, "usd"),
            "how_to_approve": APPROVE_WHERE}


# ------------------------------------------------------------------------------------------------ write tool (~1.5 cents)
class RunBudget:
    """Per-server-session cap on model-calling tool calls, so a looping client cannot run up the bill."""

    def __init__(self, max_runs: int):
        self.max_runs, self.used = max_runs, 0      # per client, from config/mcp_policy.yaml

    def take(self) -> None:
        if self.used >= self.max_runs:
            raise ToolRefused(f"run_pipeline budget used up for this session ({self.max_runs} runs). "
                              "Restart the connector or raise max_runs in config/mcp_policy.yaml.")
        self.used += 1


def run_pipeline(conn, ticket_id: str, budget: RunBudget,
                 orchestrator_factory: Optional[Callable[[Any], Any]] = None) -> dict[str, Any]:
    """Run the deterministic orchestrator on one existing ticket and persist it, exactly like `make run TICKET=`.
    conn must be a plain (tuple-row) connection: orchestrator/store.py writes in one transaction on it."""
    from orchestrator.pipeline import Orchestrator, TicketIn
    from orchestrator.store import save

    tid = check_ticket_id(ticket_id)
    row = conn.execute(
        """select t.id, t.subject, t.body, coalesce(c.role, 'unknown'), t.customer_id,
                  (select count(*) from proposed_actions p where p.ticket_id = t.id and p.status = 'pending')
           from tickets t left join contacts c on c.id = t.contact_id where t.id = %s""", (tid,)).fetchone()
    if row is None:
        raise ToolRefused(f"No ticket {tid}.")
    _, subject, body, role, customer, pending = row
    if pending:
        raise ToolRefused(f"{tid} already has {pending} proposal(s) waiting for a person in Sam's console. Re-running "
                          "could put a second, different proposal next to it, so it is refused. Approve or decline "
                          "the pending one first.")
    budget.take()
    if orchestrator_factory is None:
        from agents.action.evidence import PostgresLedger
        ledger = PostgresLedger(conn)

        def orchestrator_factory(_conn):
            return Orchestrator.default(ledger=lambda t: ledger.pack(t.ticket_id))
    from shared import tracing
    t0 = time.perf_counter()
    with tracing.ticket_span(tid, name="pipeline"):
        run = orchestrator_factory(conn).run(TicketIn(tid, subject, body, role, customer))
    save(conn, run)            # one transaction; the caller commits (server.py) together with its audit row
    d = getattr(run.triage, "decision", None)
    return {"ticket_id": tid, "route": run.route, "route_reasons": [_clean(r) for r in run.route_reasons],
            "failed_step": run.failed_step,
            "triage": None if d is None else {"category": d.category, "priority": d.priority, "risk": d.risk_tier,
                                              "injection_flag": d.injection_flag,
                                              "social_engineering_flag": d.social_engineering_flag},
            "cost_usd": round(run.cost_usd, 6), "latency_ms": int((time.perf_counter() - t0) * 1000),
            "steps": [{"step": s.step, "model": s.model if s.model_called else None, "cost_usd": round(s.cost_usd, 6),
                       "latency_ms": s.latency_ms, "outcome": s.outcome} for s in run.steps],
            "next": ("Call get_ticket for the knowledge answer, draft and any proposal. " + APPROVE_WHERE),
            "runs_left_this_session": budget.max_runs - budget.used}
