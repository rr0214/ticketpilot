"""Bug handoff: pass a real product bug to engineering once, and keep the list of customers who hit it.

    ticket investigated -> is it our bug? -> already logged? -> clear match: link it, the count goes up
                                                             -> not sure:    Sam picks from the closest bugs
                                                             -> no match:    Sam approves a drafted bug report
    linked -> a reply for Sam to send: "logged as ENG-4472, we will update you by Friday". Never a fix date.

Everything here is code and SQL: no model call, $0. Only a named human can log a bug, link an unclear match or mark a
bug fixed (bug tables' CHECK constraints refuse anything else). The customer count is counted on every read.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

import psycopg
from psycopg.rows import dict_row

from shared.audit import log_step
from shared.llm import Usage, model_config
from shared.redact import redact

from .bug_match import Match, Signature, gate, match, signature

SYSTEM = "system:bug_match"
LOCK_KEY = 7_401_228       # one matcher at a time, so two tickets cannot log the same bug twice


class HandoffError(Exception):
    """The decision was refused. Nothing was written. The message is written for people."""


def installed(conn: psycopg.Connection) -> bool:
    """The hosted demo database may predate this migration: hide the panel instead of erroring."""
    return _rows(conn, "select to_regclass('public.bug_handoffs') is not null as ok")[0]["ok"]


def _rows(conn, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    return conn.cursor(row_factory=dict_row).execute(sql, args).fetchall()


def _audit(conn, ticket_id: Optional[str], step: str, actor: str, detail: dict, outcome: str = "ok") -> None:
    log_step(conn, ticket_id=ticket_id, step=step, actor=actor, model=None, prompt_version=None, usage=Usage(),
             cost_usd=0.0, latency_ms=0, outcome=outcome, detail=detail)


def _human(by: str) -> str:
    if not re.fullmatch(r"human:\S.*", by or ""):
        raise HandoffError("only a named person can decide this (must look like 'human:<name>')")
    return by


def _lock(conn) -> None:
    conn.execute("select pg_advisory_xact_lock(%s)", (LOCK_KEY,))


def _sig(row: dict) -> Signature:
    return Signature(**row["signature"])


# ------------------------------------------------------------------------------------------------ reading
def open_bugs(conn) -> list[dict[str, Any]]:
    return _rows(conn, "select * from bugs where status = 'open' order by id")


def bug_list(conn) -> list[dict[str, Any]]:
    """Every bug with its two counts and the customers behind them. Customers, not tickets, set the priority: one
    upset customer writing five times is still one customer. An unknown sender adds a ticket, never a customer."""
    return _rows(conn, """
        select b.*, count(h.ticket_id) as tickets, count(distinct t.customer_id) as customers,
               coalesce(array_agg(distinct c.name) filter (where c.name is not null), '{}') as customer_names,
               coalesce(array_agg(h.ticket_id order by h.ticket_id) filter (where h.ticket_id is not null), '{}') as ticket_ids,
               min(h.update_by) as update_by
          from bugs b
          left join bug_handoffs h on h.bug_id = b.id and h.status = 'linked'
          left join tickets t on t.id = h.ticket_id
          left join customers c on c.id = t.customer_id
         group by b.id order by b.status = 'fixed', customers desc, b.id""")


def handoff(conn, ticket_id: str) -> Optional[dict[str, Any]]:
    rows = _rows(conn, """select h.*, b.status as bug_status, b.title as bug_title from bug_handoffs h
                          left join bugs b on b.id = h.bug_id where h.ticket_id = %s""", (ticket_id,))
    return rows[0] if rows else None


# ------------------------------------------------------------------------------------------------ the bug report
_IDS = re.compile(r"\b(?:req|evt)_[A-Za-z0-9_]*[A-Za-z0-9]\b")
_ENDPOINT = re.compile(r"\b(?:(GET|POST|PATCH|PUT|DELETE)\s+)?(/v1/[a-z_/]+)", re.I)


def draft_report(t, inv, sig: Signature, customer_fix: bool = False) -> dict[str, Any]:
    """What engineering needs, from runbook RB-004 section 2. What we do not have is listed, never filled in.
    Only a confirmed cause counts as one: an "I don't know" from the investigation stays out of the report."""
    f = getattr(inv, "finding", None) if inv.status == "found" else None
    text = redact(f"{t.subject}\n{t.body}")
    evidence = [e.id for e in f.evidence] if f else []
    m = _ENDPOINT.search(text)
    lookups = getattr(inv, "lookups", [])
    acct = next((lk.summary for lk in lookups if lk.tool == "get_account" and lk.ok), "")
    api = re.search(r'"api_version":\s*"([\d-]+)"', acct)
    ids = list(dict.fromkeys(_IDS.findall(text) + [i for i in evidence if _IDS.fullmatch(i)]))
    r = {"title": redact(t.subject)[:120], "customer_says": redact(t.body)[:600],
         "cause": redact(f.root_cause) if f else "", "account_id": t.customer_id,
         "endpoint": " ".join(x for x in (m.group(1), m.group(2)) if x) if m else None,
         "error": sig.error_code or sig.http_status, "api_version": api.group(1) if api else None,
         "ids": ids[:10], "customer_fix": customer_fix,
         "checked": [lk.source or lk.tool for lk in lookups if lk.ok and '"available":false' not in lk.summary.replace(" ", "")]}
    r["missing"] = [name for name, ok in (
        ("the confirmed cause", r["cause"]), ("the exact endpoint", r["endpoint"]), ("the API version", r["api_version"]),
        ("3 request or event IDs", len(ids) >= 3)) if not ok] + ["how many invoices or end customers are affected"]
    return r


# ------------------------------------------------------------------------------------------------ the reply
def update_day(today: date, business_days: int) -> date:
    d = today
    while business_days:
        d += timedelta(days=1)
        business_days -= d.weekday() < 5
    return d


_ES_DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_ES_MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
              "noviembre", "diciembre")


def reply(bug_id: str, language: str, update_by: Optional[date] = None) -> str:
    """The reply is a fixed text, not a model's: a template cannot be talked into promising a fix date.
    update_by = None means the bug is fixed."""
    es = language.lower().startswith("es")
    if update_by is None:
        return (f"Hola:\n\nEl problema que nos reportó ({bug_id}) ya está corregido. ¿Puede volver a intentarlo y "
                "responder a este mensaje si sigue viendo el error?\n\nSoporte de Ledgerly") if es else (
            f"Hi,\n\nThe problem you reported ({bug_id}) is now fixed. Could you try again, and reply here if you "
            "still see it?\n\nLedgerly Support")
    if es:
        day = f"{_ES_DAYS[update_by.weekday()]} {update_by.day} de {_ES_MONTHS[update_by.month - 1]}"
        return (f"Hola:\n\nGracias por avisarnos. Registramos el problema como {bug_id} y nuestro equipo de ingeniería "
                f"ya lo tiene. Le escribiremos con novedades a más tardar el {day}, aunque sigamos trabajando en ello.\n\n"
                "Todavía no tenemos una fecha de solución y no queremos adivinarla.\n\nSoporte de Ledgerly")
    return (f"Hi,\n\nThank you for reporting this. We have logged it as {bug_id} and our engineering team has it. "
            f"We will write to you with an update by {update_by:%A, %B} {update_by.day}, even if we are still working "
            "on it.\n\nWe do not have a fix date yet, and we do not want to guess one.\n\nLedgerly Support")


def _save_reply(conn, ticket_id: str, bug_id: str, language: str, update_by: Optional[date]) -> None:
    """Same audit row the drafting agent writes, so Sam's one "Draft reply" panel shows the newest reply."""
    note = "" if language.lower()[:2] in ("en", "es") else f"The customer wrote in '{language}'. Translate before sending."
    _audit(conn, ticket_id, "draft", SYSTEM, {
        "draft": {"mode": "bug_update" if update_by else "bug_fixed", "body": reply(bug_id, language, update_by),
                  "citations": [], "human_note": note, "checks_failed": []},
        "blocked": False, "skipped_reason": None, "model_called": False, "trace_id": None, "error": None})


# ------------------------------------------------------------------------------------------------ the check
def match_text(kind: str, candidates: list[str]) -> str:
    """What the "already logged?" check found, in one sentence for Sam."""
    return {"clear": f"Same product area and same error code as {candidates[0] if candidates else ''}.",
            "unsure": f"It may already be logged as {' or '.join(candidates)}.",
            "new": "No open bug looks like it."}.get(kind, "")


def record(conn, run) -> Optional[str]:
    """Check one finished pipeline run. Called inside orchestrator/store.save's transaction. Returns the row's status."""
    t, d, inv = run.ticket, getattr(run.triage, "decision", None), run.investigation
    if not installed(conn):
        return None
    _lock(conn)
    old = handoff(conn, t.ticket_id)
    if old and old["status"] == "linked":                        # a re-run must not count twice or drop the link
        if old["update_by"] or old["bug_status"] == "fixed":
            _save_reply(conn, t.ticket_id, old["bug_id"], old["language"],
                        old["update_by"] if old["bug_status"] == "open" else None)
        return "linked"
    if old and (old["decided_by"] or "").startswith("human:"):   # Sam already said it is not a bug
        return old["status"]
    ran = inv is not None and inv.status not in ("not_built", "error", "skipped")
    f = getattr(inv, "finding", None)
    g = gate(category=d.category if d else "", priority=d.priority if d else "", failed=bool(run.failed_step) or d is None,
             flagged=d is not None and (d.injection_flag or d.social_engineering_flag
                                        or bool(f and f.injection_suspected)),
             proposals=len(run.proposals), status=inv.status if ran else None,
             owner=f.next_step_owner if f else None, text=f"{t.subject}\n{t.body}")
    if g.verdict == "skip" or not ran:
        conn.execute("delete from bug_handoffs where ticket_id = %s", (t.ticket_id,))   # an older run's open question
        return None
    sig = signature(t.subject, t.body, d.entities.error_code, [e.id for e in f.evidence] if f else [])
    m = match(sig, open_bugs(conn), old["not_bugs"] if old else ())
    status, by = "pending", None
    if g.verdict == "not_a_bug":
        if m.strong:      # the fix is the customer's, yet it is a problem engineering already tracks: Sam decides
            m = Match("unsure", m.candidates, True)
        else:
            m, status, by = Match("none", []), "not_a_bug", SYSTEM
    conn.execute(
        """insert into bug_handoffs (ticket_id, status, match, reason, signature, candidates, report, language, decided_by, decided_at)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s, case when %s::text is null then null else now() end)
           on conflict (ticket_id) do update set status = excluded.status, match = excluded.match, reason = excluded.reason,
             signature = excluded.signature, candidates = excluded.candidates, report = excluded.report,
             language = excluded.language, decided_by = excluded.decided_by, decided_at = excluded.decided_at,
             bug_id = null, update_by = null""",
        (t.ticket_id, status, m.kind, g.reason, json.dumps(sig.as_dict()), m.candidates,
         json.dumps(draft_report(t, inv, sig, g.verdict == "not_a_bug")), d.language, by, by))
    _audit(conn, t.ticket_id, "bug_check", SYSTEM, {"status": status, "match": m.kind, "candidates": m.candidates,
                                                     "reason": g.reason, "signature": sig.as_dict()},
           "escalated" if status == "pending" else "ok")
    if m.kind == "clear":
        _link(conn, t.ticket_id, m.candidates[0], SYSTEM)
        status = "linked"
    if status != "not_a_bug":
        check_spike(conn, t.ticket_id)
    return status


def _next_update() -> date:
    return update_day(datetime.now(timezone.utc).date(), model_config("bug_handoff")["update_within_business_days"])


def _link(conn, ticket_id: str, bug_id: str, by: str) -> None:
    # The customer can fix it on their side (tkt_0009): the reply already drafted says how, so it stays.
    keep = _rows(conn, "select coalesce((report->>'customer_fix')::boolean, false) as k from bug_handoffs where ticket_id = %s",
                 (ticket_id,))[0]["k"]
    due = None if keep else _next_update()
    lang = conn.execute("""update bug_handoffs set status = 'linked', bug_id = %s, decided_by = %s, decided_at = now(),
                             update_by = %s where ticket_id = %s returning language""",
                        (bug_id, by, due, ticket_id)).fetchone()
    lang = lang["language"] if isinstance(lang, dict) else lang[0]
    _audit(conn, ticket_id, "bug_link", by, {"bug_id": bug_id, "update_by": due and due.isoformat()})
    if due:
        _save_reply(conn, ticket_id, bug_id, lang, due)


def _rematch(conn) -> list[str]:
    """The list of open bugs changed: look again at every ticket still waiting. Returns the tickets linked by code."""
    bugs, linked = open_bugs(conn), []
    for h in _rows(conn, "select * from bug_handoffs where status = 'pending' order by ticket_id"):
        m = match(_sig(h), bugs, h["not_bugs"])
        conn.execute("update bug_handoffs set match = %s, candidates = %s where ticket_id = %s",
                     (m.kind, m.candidates, h["ticket_id"]))
        if m.kind == "clear":
            _link(conn, h["ticket_id"], m.candidates[0], SYSTEM)
            linked.append(h["ticket_id"])
    return linked


# ------------------------------------------------------------------------------------------------ Sam's decisions
def _pending(conn, ticket_id: str, allowed: tuple = ("pending", "not_a_bug")) -> dict:
    _lock(conn)
    h = handoff(conn, ticket_id)
    if h is None:
        raise HandoffError(f"{ticket_id} has no bug check to decide")
    if h["status"] not in allowed:
        raise HandoffError(f"{ticket_id} is already {h['status'].replace('_', ' ')}"
                           + (f" ({h['bug_id']})" if h["bug_id"] else ""))
    return h


def log_bug(conn, ticket_id: str, *, by: str, title: Optional[str] = None) -> tuple[str, list[str]]:
    """Sam approves the drafted report. Returns (new bug id, other waiting tickets that clearly match it)."""
    _human(by)
    with conn.transaction():
        h = _pending(conn, ticket_id)
        sig, r = _sig(h), h["report"]
        if match(sig, open_bugs(conn), h["not_bugs"]).kind == "clear":
            raise HandoffError("this bug was logged a moment ago; link the ticket to it instead")
        title = (title or r["title"]).strip()
        if not title:
            raise HandoffError("a bug needs a title")
        bug = _rows(conn, """insert into bugs (title, area, error_code, http_status, summary, report, created_by)
                             values (%s,%s,%s,%s,%s,%s,%s) returning id""",
                    (title, sig.area, sig.error_code, sig.http_status, r["cause"] or r["customer_says"], json.dumps(r), by))[0]["id"]
        _audit(conn, ticket_id, "bug_log", by, {"bug_id": bug, "title": title})
        # Sam says it is our bug, so the customer gets the bug reply even if the AI had blamed their side.
        conn.execute("update bug_handoffs set report = report || '{\"customer_fix\": false}' where ticket_id = %s", (ticket_id,))
        _link(conn, ticket_id, bug, by)
        return bug, _rematch(conn)


def link(conn, ticket_id: str, bug_id: str, *, by: str) -> None:
    _human(by)
    with conn.transaction():
        _pending(conn, ticket_id)
        if bug_id not in {b["id"] for b in open_bugs(conn)}:
            raise HandoffError(f"{bug_id} is not an open bug")
        conn.execute("update bug_handoffs set not_bugs = array_remove(not_bugs, %s) where ticket_id = %s", (bug_id, ticket_id))
        _link(conn, ticket_id, bug_id, by)
        check_spike(conn, ticket_id)


def not_a_bug(conn, ticket_id: str, *, by: str) -> None:
    _human(by)
    with conn.transaction():
        _pending(conn, ticket_id, ("pending",))
        conn.execute("""update bug_handoffs set status = 'not_a_bug', decided_by = %s, decided_at = now(),
                          reason = 'A person decided this is not a Ledgerly bug.' where ticket_id = %s""", (by, ticket_id))
        _audit(conn, ticket_id, "bug_dismiss", by, {})


def unlink(conn, ticket_id: str, *, by: str) -> None:
    """Undo a wrong match: the count drops and the ticket comes back to Sam. It never links to that bug by itself again."""
    _human(by)
    with conn.transaction():
        h = _pending(conn, ticket_id, ("linked",))
        gone = h["not_bugs"] + [h["bug_id"]]
        m = match(_sig(h), open_bugs(conn), gone)
        conn.execute("""update bug_handoffs set status = 'pending', bug_id = null, update_by = null, decided_by = null,
                          decided_at = null, not_bugs = %s, match = %s, candidates = %s, reason = %s where ticket_id = %s""",
                     (gone, m.kind, m.candidates, f"A person said this is not {h['bug_id']}.", ticket_id))
        _audit(conn, ticket_id, "bug_unlink", by, {"bug_id": h["bug_id"]})
        if h["update_by"] is None:      # the drafted reply was never replaced
            return
        _audit(conn, ticket_id, "draft", SYSTEM, {
            "draft": None, "blocked": False, "model_called": False, "trace_id": None, "error": None,
            "skipped_reason": "the bug link was undone: a person writes this reply until the ticket is sorted"})


def update_sent(conn, bug_id: str, *, by: str) -> date:
    """Sam has written to the customers, so the next promised update moves out. A promised date nobody tracks is worse
    than no date."""
    _human(by)
    with conn.transaction():
        due = _next_update()
        if not conn.execute("""update bug_handoffs h set update_by = %s from bugs b
                               where h.bug_id = %s and b.id = h.bug_id and b.status = 'open' and h.update_by is not null returning 1""", (due, bug_id)).fetchone():
            raise HandoffError(f"{bug_id} has no customers waiting for an update")
        _audit(conn, None, "bug_update_sent", by, {"bug_id": bug_id, "next_update_by": due.isoformat()})
        return due


def mark_fixed(conn, bug_id: str, *, by: str) -> list[str]:
    """Close the bug and draft one closing reply per ticket. Returns the ticket ids. Sam still sends each one."""
    _human(by)
    with conn.transaction():
        _lock(conn)
        if not conn.execute("""update bugs set status = 'fixed', fixed_by = %s, fixed_at = now()
                               where id = %s and status = 'open' returning id""", (by, bug_id)).fetchone():
            raise HandoffError(f"{bug_id} is not an open bug")
        rows = _rows(conn, "select ticket_id, language from bug_handoffs where bug_id = %s order by ticket_id", (bug_id,))
        for r in rows:
            _save_reply(conn, r["ticket_id"], bug_id, r["language"], None)
        _audit(conn, None, "bug_fixed", by, {"bug_id": bug_id, "tickets": [r["ticket_id"] for r in rows]})
        _rematch(conn)
        return [r["ticket_id"] for r in rows]


# ------------------------------------------------------------------------------------------------ spike alert
def most_in_window(reports: list[tuple[datetime, str]], minutes: int) -> int:
    """The most DIFFERENT customers inside any window of this length."""
    rs = sorted(reports)
    return max((len({c for at, c in rs[i:] if at - start <= timedelta(minutes=minutes)})
                for i, (start, _) in enumerate(rs)), default=0)


def check_spike(conn, ticket_id: str) -> Optional[dict]:
    """Many customers on one problem at once can be an outage that no single ticket shows, so on-call hears about it
    before anyone has approved a bug report. Tickets still waiting are grouped by area and error."""
    cfg = model_config("bug_handoff")["spike"]
    me = _rows(conn, "select h.*, t.created_at as at from bug_handoffs h join tickets t on t.id = h.ticket_id "
                     "where h.ticket_id = %s", (ticket_id,))[0]
    s = me["signature"]
    err = s["error_code"] or s["http_status"]
    if me["bug_id"]:
        key, where, args = me["bug_id"], "h.bug_id = %s", (me["bug_id"],)
    elif err:
        key = f"{s['area']} {err}"
        where = "h.status = 'pending' and h.signature->>'area' = %s and coalesce(h.signature->>'error_code', h.signature->>'http_status') = %s"
        args = (s["area"], err)
    else:
        return None
    near = timedelta(minutes=cfg["within_minutes"])
    rows = _rows(conn, f"""select t.created_at as at, t.customer_id as c from bug_handoffs h join tickets t on t.id = h.ticket_id
                           where {where} and t.customer_id is not null and t.created_at between %s and %s""",
                 args + (me["at"] - near, me["at"] + near))
    n = most_in_window([(r["at"], r["c"]) for r in rows], cfg["within_minutes"])
    if n < cfg["customers"]:
        return None
    # Once per problem per day: the audit row is the memory, as in orchestrator/alerts.py.
    if _rows(conn, """select 1 from audit_log where step = 'bug_spike' and detail->>'key' = %s
                        and abs(extract(epoch from (detail->>'at')::timestamptz - %s)) < 86400""", (key, me["at"])):
        return None
    d = {"key": key, "bug_id": me["bug_id"], "customers": n, "within_minutes": cfg["within_minutes"],
         "at": me["at"].isoformat(), "owner": "on_call", "channel": "console"}
    _audit(conn, ticket_id, "bug_spike", SYSTEM, d, "escalated")
    return d


def spikes(conn, now: datetime) -> list[dict]:
    """Spike alerts from the last 24 hours, for the console banner."""
    return [r["detail"] for r in _rows(conn, """select detail from audit_log where step = 'bug_spike'
              and (detail->>'at')::timestamptz > %s order by id desc""", (now - timedelta(hours=24),))]
