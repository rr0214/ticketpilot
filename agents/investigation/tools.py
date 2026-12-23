"""Read-only lookup tools for the investigation agent, and the two backends that answer them.

Design rules (each enforced in code, not in the prompt):
  1. Read-only. No tool writes, replays, refunds or sends. The Postgres backend runs every query inside a
     READ ONLY transaction, so even a bug in this file cannot write (the database refuses).
  2. Tenant-scoped. No tool takes an account id. The backend is bound to the SENDER's account before the loop
     starts (same rule as agents/action/evidence.py), so a ticket that names "acct_other" cannot point the agent
     at someone else's data.
  3. Small outputs. Every result is compact JSON with a row cap: the loop re-sends history every turn, so a
     500-row dump would cost on every later call.

Two backends, one interface (call(name, args) -> dict):
  PostgresTools  production: customers, invoices, payments, webhook_events. API request logs and metered usage
                 are not in the schema yet; those tools answer {"available": false} so the agent says
                 "I don't know" instead of guessing.
  FixtureTools   evals: agents/investigation/evals/world_v1.json, what the systems would show for each ticket.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional, Protocol

HERE = Path(__file__).resolve().parent
WORLD = HERE / "evals" / "world_v1.json"
MAX_ROWS = 12

_NULLABLE_STR = {"type": ["string", "null"]}

# Order is fixed (it is part of the cached prompt prefix). Descriptions say what each tool can and cannot show,
# because tool choice is the agent's main decision and "which tool has the answer" is what it reasons about.
LOOKUP_TOOLS: list[dict] = [
    {"name": "get_account",
     "description": "The sender's Ledgerly account: plan, billing interval, status, API version, webhook endpoint "
                    "and its status, and plan/interval change records with the API version before and after.",
     "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}},
    {"name": "list_invoices",
     "description": "Ledgerly invoices billed to the sender's account, newest first: id, period, total, currency, "
                    "status, description (plan vs usage lines). months = how many months back (1-12).",
     "input_schema": {"type": "object", "properties": {"months": {"type": "integer"}},
                      "required": ["months"], "additionalProperties": False}},
    {"name": "list_payments",
     "description": "Charges and refunds on the sender's account: id, invoice_id, type, status, amount, created_at, "
                    "failure_reason, refunded_payment_id. invoice_id = null for all recent payments.",
     "input_schema": {"type": "object", "properties": {"invoice_id": _NULLABLE_STR},
                      "required": ["invoice_id"], "additionalProperties": False}},
    {"name": "webhook_delivery_summary",
     "description": "Webhook deliveries Ledgerly sent to the sender's endpoint, grouped by event type, API version, "
                    "delivery status and HTTP status, with counts, first/last time and the last error. Start here "
                    "for any webhook problem.",
     "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}},
    {"name": "list_webhook_events",
     "description": "Individual webhook events (max 5): id, type, API version, status, HTTP status, attempts, "
                    "last_error and the payload's top-level field names. Filter by event_type and status "
                    "(delivered | failed | pending); null = any.",
     "input_schema": {"type": "object",
                      "properties": {"event_type": _NULLABLE_STR, "status": _NULLABLE_STR, "limit": {"type": "integer"}},
                      "required": ["event_type", "status", "limit"], "additionalProperties": False}},
    {"name": "api_request_summary",
     "description": "Ledgerly's API request log for the sender's account, grouped by endpoint, HTTP status and "
                    "error code: counts, first/last time, peak requests per second, the API key id used, and "
                    "sample request ids (with idempotency keys where sent). endpoint = e.g. 'POST /v1/invoices', "
                    "null = all endpoints.",
     "input_schema": {"type": "object", "properties": {"endpoint": _NULLABLE_STR},
                      "required": ["endpoint"], "additionalProperties": False}},
    {"name": "usage_by_period",
     "description": "Metered usage recorded for the sender's account: per month, or per day within one month "
                    "(granularity 'day' with month 'YYYY-MM'), with the API key that generated it and any known "
                    "metering incidents.",
     "input_schema": {"type": "object",
                      "properties": {"granularity": {"type": "string", "enum": ["month", "day"]}, "month": _NULLABLE_STR},
                      "required": ["granularity", "month"], "additionalProperties": False}},
]
# Which Ledgerly system each lookup reads. Stored with every result so a person can check it at the source.
SOURCES = {"get_account": "accounts", "list_invoices": "invoices", "list_payments": "payments",
           "webhook_delivery_summary": "webhook_events", "list_webhook_events": "webhook_events",
           "api_request_summary": "api_request_log", "usage_by_period": "usage_meter"}
LOOKUP_NAMES = [t["name"] for t in LOOKUP_TOOLS]

REPORT_TOOL: dict = {
    "name": "report_finding",
    "description": "End the investigation. Call exactly once, when you have found the cause, when the answer waits "
                   "on a record that is still pending, or when the data cannot settle it. Every evidence id must appear verbatim in a tool result or a KB citation key.",
    "input_schema": {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["found", "blocked", "inconclusive"]},
            "root_cause": {"type": "string"},
            "evidence": {"type": "array", "items": {
                "type": "object", "properties": {"id": {"type": "string"}, "fact": {"type": "string"}},
                "required": ["id", "fact"], "additionalProperties": False}},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
            "what_is_missing": {"type": "string"},
            "waiting_on": {"type": "string"},
            "next_step_owner": {"type": "string", "enum": ["engineering", "billing_team", "merchant", "none"]},
            "injection_suspected": {"type": "boolean"},
        },
        "required": ["status", "root_cause", "evidence", "confidence", "what_is_missing", "waiting_on",
                     "next_step_owner",
                     "injection_suspected"],
        "additionalProperties": False,
    },
}


def tool_specs() -> list[dict]:
    return [{**t, "strict": True} for t in LOOKUP_TOOLS + [REPORT_TOOL]]


class Tools(Protocol):
    def call(self, name: str, args: dict) -> dict: ...


def _cap(rows: list, n: int = MAX_ROWS) -> dict:
    out = {"rows": rows[:n], "total_rows": len(rows)}
    if len(rows) > n:
        out["truncated"] = True
    return out


def unavailable(what: str) -> dict:
    return {"available": False, "reason": f"{what} is not available for this account in this environment"}


# ---------------------------------------------------------------------------------------------- evals
def load_world() -> dict:
    return json.loads(WORLD.read_text())


class FixtureTools:
    """Answers from one world row: what Ledgerly's systems would show for this ticket's sender."""

    def __init__(self, row: dict):
        self.w = row

    def call(self, name: str, args: dict) -> dict:
        w = self.w
        if name == "get_account":
            return w["account"] if w.get("account") else {"available": False, "reason": "sender matches no account"}
        if name == "list_invoices":
            return _cap(w.get("invoices", []))   # fixtures hold only the months that matter
        if name == "list_payments":
            rows = w.get("payments", [])
            if args.get("invoice_id"):
                rows = [p for p in rows if p.get("invoice_id") == args["invoice_id"]]
            return _cap(rows)
        if name == "webhook_delivery_summary":
            return _cap(w["webhook_groups"]) if "webhook_groups" in w else unavailable("webhook delivery data")
        if name == "list_webhook_events":
            if "webhook_events" not in w:
                return unavailable("webhook event data")
            rows = [e for e in w["webhook_events"]
                    if (not args.get("event_type") or e.get("event_type") == args["event_type"])
                    and (not args.get("status") or e.get("status") == args["status"])]
            return _cap(rows, max(1, min(int(args.get("limit") or 5), 5)))
        if name == "api_request_summary":
            if "api_requests" not in w:
                return unavailable("the API request log")
            rows = [r for r in w["api_requests"] if not args.get("endpoint")
                    or r.get("endpoint", "").lower() == str(args["endpoint"]).lower()]
            return _cap(rows)
        if name == "usage_by_period":
            u = w.get("usage")
            if not u:
                return unavailable("metered usage")
            if args.get("granularity") == "day":
                month = args.get("month") or ""
                days = (u.get("daily") or {}).get(month)
                if days is None:
                    return {"meter": u.get("meter"), "available": False,
                            "reason": f"no daily breakdown recorded for {month or 'that month'}",
                            "months_with_daily_data": sorted((u.get("daily") or {}).keys())}
                return {"meter": u.get("meter"), "month": month, **_cap(days, 31),
                        "known_metering_incidents": u.get("known_metering_incidents", [])}
            return {k: v for k, v in u.items() if k != "daily"}
        raise KeyError(name)


# ----------------------------------------------------------------------------------------- production
class PostgresTools:
    """Bound to one customer before the loop starts. Uses its OWN autocommit connection so every lookup is a fresh
    READ ONLY transaction (it cannot share the orchestrator's connection: SET TRANSACTION READ ONLY must be the
    first statement of a transaction, and the orchestrator's may already be open)."""

    def __init__(self, customer_id: Optional[str], url: Optional[str] = None):
        self.cid = customer_id
        self.url = url
        self._conn = None

    @property
    def conn(self):
        if self._conn is None:
            from shared import db
            self._conn = db.connect(self.url)
            self._conn.autocommit = True
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _rows(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.conn.transaction():
            self.conn.execute("set transaction read only")
            cur = self.conn.execute(sql, args)
            cols = [c.name for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    @staticmethod
    def _clean(rows: list[dict]) -> list[dict]:
        return json.loads(json.dumps(rows, default=str))

    def call(self, name: str, args: dict) -> dict:
        if not self.cid:
            return {"available": False, "reason": "sender matches no account"}
        if name == "get_account":
            r = self._rows("""select id, plan, billing_interval, status, api_version, webhook_url,
                                     current_period_start, current_period_end, cancel_at_period_end, cancelled_at
                              from customers where id=%s""", (self.cid,))
            return self._clean(r)[0] if r else {"available": False, "reason": "account not found"}
        if name == "list_invoices":
            m = max(1, min(int(args.get("months") or 3), 12))
            r = self._rows("""select id, number, status, billing_interval, plan, amount_due_cents/100.0 as total,
                                     amount_paid_cents/100.0 as paid, currency, period_start, period_end, description
                              from invoices where customer_id=%s and period_start > now() - make_interval(months => %s)
                              order by period_start desc""", (self.cid, m))
            return _cap(self._clean(r))
        if name == "list_payments":
            sql = """select id, invoice_id, type, status, amount_cents/100.0 as amount, currency, created_at,
                            failure_reason, refunded_payment_id, idempotency_key
                     from payments where customer_id=%s"""
            a: tuple = (self.cid,)
            if args.get("invoice_id"):
                sql += " and invoice_id=%s"
                a += (args["invoice_id"],)
            return _cap(self._clean(self._rows(sql + " order by created_at desc", a)))
        if name == "webhook_delivery_summary":
            r = self._rows("""select event_type, api_version, delivery_status as status, http_status, count(*) as count,
                                     min(created_at) as first, max(created_at) as last, max(last_error) as last_error,
                                     (array_agg(id order by created_at))[1:2] as sample_event_ids
                              from webhook_events where customer_id=%s group by 1,2,3,4 order by min(created_at)""",
                           (self.cid,))
            return _cap(self._clean(r)) if r else {"rows": [], "total_rows": 0}
        if name == "list_webhook_events":
            lim = max(1, min(int(args.get("limit") or 5), 5))
            r = self._rows("""select id, event_type, api_version, delivery_status as status, http_status, attempt_count,
                                     last_error, created_at, (select array_agg(k) from jsonb_object_keys(payload) k) as payload_fields
                              from webhook_events where customer_id=%s
                                and (%s::text is null or event_type=%s) and (%s::text is null or delivery_status=%s)
                              order by created_at desc limit %s""",
                           (self.cid, args.get("event_type"), args.get("event_type"), args.get("status"),
                            args.get("status"), lim))
            return _cap(self._clean(r), 5)
        if name == "api_request_summary":
            return unavailable("the API request log")
        if name == "usage_by_period":
            return unavailable("metered usage")
        raise KeyError(name)
