"""Where every ticket stands right now: verified complete, blocked or escalated, with the named owner.

Reads the database and applies shared/end_labels.ticket_label. Nothing is stored, so approving a refund or a payment
settling changes the label on the next read; there is no second copy to go stale. $0, no model call.
Used by Sam's console and by the deadline alerts (orchestrator/alerts.py), so both always agree.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

from shared.end_labels import EndLabel, deadline, ticket_label
from shared.llm import model_config

EXECUTABLE = {"refund"}   # action types the executor has a handler for; others are carried out by a person

# An investigate row counts only if it belongs to the ticket's LATEST run: exactly one route row follows it, because
# store.save writes the route row last. An older run's "blocked" is history.
CURRENT = """(select count(*) from audit_log r where r.ticket_id = a.ticket_id and r.step = 'route' and r.id > a.id) = 1"""

STATE_SQL = f"""
select t.id, t.subject, t.priority, t.status, t.created_at, t.sla_due_at, t.first_responded_at,
       r.detail->>'route' as route, r.detail->'reasons' as reasons,
       coalesce(tr.injection_flag or tr.social_engineering_flag, false) as flagged,
       i.detail as inv, i.created_at as inv_at,
       exists (select 1 from audit_log g where g.ticket_id = t.id and g.step = 'recheck' and g.id > i.id
                 and g.detail->>'status' = 'gave_up') as gave_up,
       p.id as action_id, p.status as action_status, p.action_type, p.rationale as action_rationale
from tickets t
left join lateral (select detail from audit_log where ticket_id = t.id and step = 'route' order by id desc limit 1) r on true
left join lateral (select injection_flag, social_engineering_flag from triage_results where ticket_id = t.id
                   order by created_at desc, id desc limit 1) tr on true
left join lateral (select a.id, a.detail, a.created_at from audit_log a where a.ticket_id = t.id
                     and a.step = 'investigate' and {CURRENT} order by a.id desc limit 1) i on true
left join lateral (select id, status, action_type, rationale from proposed_actions where ticket_id = t.id
                   order by created_at desc, id desc limit 1) p on true
order by t.id"""


def ticket_states(conn: psycopg.Connection, now: datetime) -> list[dict[str, Any]]:
    """One dict per ticket: the columns above plus 'end' (EndLabel, or None if the AI has not processed it)."""
    cfg = model_config("investigation")["recheck"]
    cur = conn.cursor(row_factory=dict_row)
    rows = cur.execute(STATE_SQL).fetchall()
    ex: dict[int, str] = {}
    held: set[str] = set()
    # A database from before the executor migration has neither table: labels still work, without execution facts.
    if cur.execute("select to_regclass('public.action_executions') is not null as ok").fetchone()["ok"]:
        ex = {r["proposed_action_id"]: r["status"] for r in
              cur.execute("select proposed_action_id, status from action_executions").fetchall()}
        held = {r["scope"] for r in cur.execute("select scope from kill_switches where engaged").fetchall()}
    bugs: dict[str, dict] = {}
    if cur.execute("select to_regclass('public.bug_handoffs') is not null as ok").fetchone()["ok"]:
        bugs = {b["ticket_id"]: b for b in cur.execute(
            """select h.ticket_id, h.status, h.match, h.bug_id, b.status as bug_status
               from bug_handoffs h left join bugs b on b.id = h.bug_id""").fetchall()}
    for r in rows:
        inv = None
        d = r["inv"] or {}
        if d.get("status") == "blocked":
            inv = {"status": "blocked", "waiting_on": d.get("waiting_on"), "kind": d.get("waiting_kind"),
                   "gave_up": r["gave_up"], "deadline": deadline(d.get("waiting_kind"), r["inv_at"], cfg)}
        r["end"] = ticket_label(
            ticket_status=r["status"], route=r["route"], flagged=r["flagged"], action_status=r["action_status"],
            action_type=r["action_type"], execution_status=ex.get(r["action_id"]),
            held_by_switch=r["action_status"] == "approved" and bool(held & {"global", f"action:{r['action_type']}"}),
            executable=r["action_type"] in EXECUTABLE, investigation=inv, bug=bugs.get(r["id"]), now=now)
    return rows


def end_labels(conn: psycopg.Connection, now: datetime) -> dict[str, EndLabel]:
    return {r["id"]: r["end"] for r in ticket_states(conn, now) if r["end"]}
