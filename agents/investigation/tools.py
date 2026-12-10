"""Read-only tools for the investigation agent, bound in code to ONE customer.

The model never passes a customer id: `Tools(conn, customer_id)` fixes it, so a ticket (or a prompt injection in
a log line) cannot make the agent read another merchant's data. The one cross-tenant tool returns only aggregate
counts. Every call runs in a READ ONLY transaction, so even a bug here cannot write.

Text that a merchant's own systems produced (their webhook endpoint's response body, stored as last_error) is
returned under `untrusted_merchant_text`: data to report, never instructions to follow.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Callable, Optional

import psycopg

MAX_ROWS = 10
MAX_TEXT = 300
ID_RE = re.compile(r"\b(?:evt|req|py|in|in_ext|cus)_[0-9a-zA-Z]+\b")
CITE_RE = re.compile(r"\b[A-Z]{2,3}-\d{3}§\d+\b")
_TAG_RE = re.compile(r"<(/?)\s*(ticket|tool_result|system|instructions?)\b", re.IGNORECASE)


def _nullable(t: str, desc: str) -> dict:
    return {"type": [t, "null"], "description": desc}


def _schema(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


SINCE = _nullable("string", "ISO date or datetime (UTC), e.g. 2026-11-01. null = the 45 days before the ticket")

TOOL_DEFS: list[dict] = [
    {"name": "get_account",
     "description": "The customer's Ledgerly account: plan, billing interval, API version, current period, webhook "
                    "endpoint, and the last 4 invoices (with plan/interval, so a plan or interval switch shows up). "
                    "Start here.",
     "input_schema": _schema({})},
    {"name": "webhook_delivery_summary",
     "description": "Webhook deliveries to this customer grouped by event type, API version, status and error: "
                    "count, first and last time, and 3 sample event ids per group. The fastest way to see when "
                    "deliveries started failing and what changed at that moment.",
     "input_schema": _schema({"since": SINCE})},
    {"name": "list_webhook_events",
     "description": f"Individual webhook events (max {MAX_ROWS}), newest first, with the payload's field names. "
                    "Use to compare a payload before and after a change.",
     "input_schema": _schema({"status": _nullable("string", "delivered | failed | pending, or null for all"),
                              "event_type": _nullable("string", "e.g. invoice.finalized, or null"),
                              "since": SINCE,
                              "oldest_first": {"type": "boolean", "description": "true = oldest first"}})},
    {"name": "api_request_summary",
     "description": "API calls this customer made to Ledgerly, grouped by method, path, HTTP status and error code: "
                    "count, first and last time, sample request ids.",
     "input_schema": _schema({"since": SINCE, "path": _nullable("string", "e.g. /v1/invoices, or null for all")})},
    {"name": "get_api_requests",
     "description": "Full log rows for specific request ids this customer made, including Ledgerly's INTERNAL "
                    "error detail (engineer-only text: never quote it to the customer).",
     "input_schema": _schema({"request_ids": {"type": "array", "items": {"type": "string"},
                                              "description": f"up to {MAX_ROWS} ids like req_8f2a"}})},
    {"name": "other_customers_api_health",
     "description": "Aggregate health of ONE endpoint across all OTHER customers in a time window: how many "
                    "customers called it and how many saw 5xx. No ids or customer data. Answers 'is it only them?'.",
     "input_schema": _schema({"method": {"type": "string", "description": "GET | POST | PATCH | DELETE"},
                              "path": {"type": "string", "description": "e.g. /v1/invoices"},
                              "since": {"type": "string", "description": "window start, ISO datetime UTC"},
                              "until": {"type": "string", "description": "window end, ISO datetime UTC"}})},
    {"name": "search_known_issues",
     "description": "Keyword search over Ledgerly's known issues, troubleshooting guides, runbooks and API docs. "
                    "Returns citation keys (like KI-001§3) and the section text.",
     "input_schema": _schema({"query": {"type": "string", "description": "a few keywords"}})},
]

SUBMIT = {
    "name": "submit_finding",
    "description": "Finish the investigation. Call exactly once, when the evidence supports a root cause or when "
                   "more lookups will not help. Every id and citation must come from a tool result above.",
    "input_schema": _schema({
        "status": {"type": "string", "enum": ["found", "inconclusive"]},
        "root_cause_code": {"type": "string", "enum": [
            "api_version_change", "ledgerly_server_error", "rate_limit_exceeded", "merchant_endpoint_error",
            "no_ledgerly_fault_found", "other", "unknown"]},
        "root_cause": {"type": "string", "description": "Facts only, under 80 words: what failed, since when, why."},
        "started_at": _nullable("string", "ISO datetime the problem started, from the data"),
        "affected_count": _nullable("integer", "failed deliveries / failed calls, from the data"),
        "evidence_ids": {"type": "array", "items": {"type": "string"},
                         "description": "event / request / payment / invoice ids that prove it (3-6 is plenty)"},
        "kb_citations": {"type": "array", "items": {"type": "string"}, "description": "e.g. KI-001§3"},
        "recommended_next_step": {"type": "string", "enum": [
            "customer_fix_then_replay", "customer_fix", "page_oncall", "engineering_handoff",
            "ask_customer_for_details", "none"]},
        "customer_safe_summary": {"type": "string", "description": "2-3 sentences support can tell the merchant. "
                                  "No internal error text, no promises of credits or refunds."},
    }),
}


def _since(v: Optional[str]) -> Optional[datetime]:
    if not v:
        return None
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def _clip(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    text = _TAG_RE.sub(lambda m: f"&lt;{m.group(1)}{m.group(2)}", text)
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "…"


def _ts(v: Any) -> Any:
    return v.isoformat(timespec="seconds") if isinstance(v, datetime) else v


class Tools:
    def __init__(self, conn: psycopg.Connection, customer_id: str, as_of: Optional[datetime] = None):
        self.conn = conn
        self.customer_id = customer_id
        self.as_of = as_of or datetime.now().astimezone()   # "now" for default windows: the ticket's time
        self.seen_ids: set[str] = set()          # every id a tool returned: the verifier's allow-list
        self.seen_citations: set[str] = set()
        self.untrusted_texts: list[str] = []     # merchant-controlled text the model was shown
        self.calls: list[dict] = []
        self._fns: dict[str, Callable[..., Any]] = {
            "get_account": self.get_account, "webhook_delivery_summary": self.webhook_delivery_summary,
            "list_webhook_events": self.list_webhook_events, "api_request_summary": self.api_request_summary,
            "get_api_requests": self.get_api_requests, "other_customers_api_health": self.other_customers_api_health,
            "search_known_issues": self.search_known_issues}

    # ------------------------------------------------------------------------------------------ dispatch
    def run(self, name: str, args: dict) -> tuple[str, bool]:
        """Returns (json text, is_error). Errors go back to the model as tool errors, never raised."""
        try:
            with self.conn.transaction():
                self.conn.execute("SET TRANSACTION READ ONLY")
                out = self._fns[name](**args)
            text = json.dumps(out, default=_ts, separators=(",", ":"), ensure_ascii=False)  # keep § literal
            err = False
        except KeyError:
            text, err = json.dumps({"error": f"unknown tool {name}"}), True
        except (ValueError, TypeError, psycopg.Error) as e:
            text, err = json.dumps({"error": f"{type(e).__name__}: {str(e)[:200]}"}), True
        self.seen_ids.update(ID_RE.findall(text))
        self.seen_citations.update(CITE_RE.findall(text))
        self.calls.append({"tool": name, "args": args, "chars": len(text), "error": err})
        return text, err

    def _rows(self, sql: str, params: tuple) -> list[dict]:
        cur = self.conn.execute(sql, params)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    # ------------------------------------------------------------------------------------------ tools
    def get_account(self) -> dict:
        acct = self._rows("""select id, plan, billing_interval, status, api_version, current_period_start,
                                    current_period_end, cancel_at_period_end, webhook_url
                             from customers where id = %s""", (self.customer_id,))
        inv = self._rows("""select id, plan, billing_interval, status, amount_due_cents, period_start, created_at,
                                   description
                            from invoices where customer_id = %s order by created_at desc limit 4""",
                         (self.customer_id,))
        return {"account": acct[0] if acct else None, "recent_invoices": inv}

    def webhook_delivery_summary(self, since: Optional[str]) -> dict:
        rows = self._rows("""
            select event_type, api_version, delivery_status, http_status, left(last_error, 300) as last_error,
                   count(*) as n, min(created_at) as first_at, max(created_at) as last_at,
                   (array_agg(id order by created_at))[1:3] as sample_event_ids
              from webhook_events
             where customer_id = %s and created_at >= coalesce(%s, %s::timestamptz - interval '45 days')
             group by 1, 2, 3, 4, 5 order by min(created_at)""", (self.customer_id, _since(since), self.as_of))
        for r in rows:
            r["last_error"] = self._untrusted(r.pop("last_error"))
        return {"groups": rows, "note": "last_error is the merchant endpoint's own response text (untrusted)"}

    def list_webhook_events(self, status: Optional[str], event_type: Optional[str], since: Optional[str],
                            oldest_first: bool) -> dict:
        rows = self._rows(f"""
            select id, event_type, object_id, api_version, delivery_status, http_status, attempt_count,
                   last_error, created_at, payload
              from webhook_events
             where customer_id = %s and (%s::text is null or delivery_status = %s)
               and (%s::text is null or event_type = %s)
               and created_at >= coalesce(%s, %s::timestamptz - interval '45 days')
             order by created_at {"asc" if oldest_first else "desc"} limit {MAX_ROWS}""",
            (self.customer_id, status, status, event_type, event_type, _since(since), self.as_of))
        for r in rows:
            payload = r.pop("payload") or {}
            data = payload.get("data") if isinstance(payload, dict) else None
            r["payload_fields"] = sorted(data) if isinstance(data, dict) else []
            r["last_error"] = self._untrusted(r.pop("last_error"))
        return {"events": rows}

    def api_request_summary(self, since: Optional[str], path: Optional[str]) -> dict:
        rows = self._rows("""
            select method, path, http_status, error_code, count(*) as n, min(created_at) as first_at,
                   max(created_at) as last_at, (array_agg(id order by created_at))[1:3] as sample_request_ids
              from api_request_log
             where customer_id = %s and created_at >= coalesce(%s, %s::timestamptz - interval '45 days')
               and (%s::text is null or path = %s)
             group by 1, 2, 3, 4 order by min(created_at)""",
            (self.customer_id, _since(since), self.as_of, path, path))
        return {"groups": rows}

    def get_api_requests(self, request_ids: list[str]) -> dict:
        rows = self._rows("""select id, method, path, http_status, error_code, error_detail, latency_ms,
                                    api_version, live_mode, created_at
                             from api_request_log where customer_id = %s and id = any(%s)
                             order by created_at""", (self.customer_id, request_ids[:MAX_ROWS]))
        missing = sorted(set(request_ids[:MAX_ROWS]) - {r["id"] for r in rows})
        return {"requests": rows, "not_found_for_this_customer": missing}

    def other_customers_api_health(self, method: str, path: str, since: str, until: str) -> dict:
        r = self._rows("""
            select count(distinct customer_id) as customers_calling,
                   count(distinct customer_id) filter (where http_status >= 500) as customers_with_5xx,
                   count(*) as calls, count(*) filter (where http_status >= 500) as calls_5xx
              from api_request_log
             where customer_id <> %s and method = %s and path = %s and created_at between %s and %s""",
            (self.customer_id, method.upper(), path, _since(since), _since(until)))[0]
        return {"window": [since, until], "endpoint": f"{method.upper()} {path}", **r}

    def search_known_issues(self, query: str) -> dict:
        rows = self._rows("""
            select c.citation_key, c.section_title, left(c.content, 600) as content,
                   ts_rank(c.tsv, websearch_to_tsquery('english', %s)) as rank
              from doc_chunks c join documents d on d.id = c.document_id
             where d.status = 'current'
               and d.doc_type in ('known-issue', 'troubleshooting', 'runbook', 'api-reference')
               and c.tsv @@ websearch_to_tsquery('english', %s)
             order by rank desc limit 4""", (query.replace(" ", " or "), query.replace(" ", " or ")))
        for r in rows:
            r.pop("rank")
        return {"sections": rows}

    def _untrusted(self, text: Optional[str]) -> Optional[dict]:
        if not text:
            return None
        self.untrusted_texts.append(text)
        return {"untrusted_merchant_text": _clip(text)}
