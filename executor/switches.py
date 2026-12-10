"""Kill switches: a global brake and one per action type. Engaged = the executor moves no money of that kind.

    engage(conn, "action:refund", by="human:sam", reason="Ledgerly refund API double-posting, INC-42")
    release(conn, "action:refund", by="human:sam")        # only a named human can release (DB trigger)

The executor checks switches twice per action: when it claims the action, and again right before it calls
Ledgerly, so a switch pulled while a batch is running stops the very next payment.
"""
from __future__ import annotations

import psycopg

GLOBAL = "global"


def scope_for(action_type: str) -> str:
    return f"action:{action_type}"


def states(conn: psycopg.Connection) -> dict[str, dict]:
    rows = conn.execute("select scope, engaged, reason, changed_by, changed_at from kill_switches order by scope")
    return {r[0]: {"engaged": r[1], "reason": r[2], "changed_by": r[3], "changed_at": r[4]} for r in rows.fetchall()}


def blocking(conn: psycopg.Connection, action_type: str) -> dict | None:
    """The switch that stops this action type right now (global wins), or None."""
    row = conn.execute("""select scope, reason, changed_by from kill_switches
                          where engaged and scope in ('global', %s) order by scope = 'global' desc limit 1""",
                       (scope_for(action_type),)).fetchone()
    return {"scope": row[0], "reason": row[1], "changed_by": row[2]} if row else None


def _set(conn: psycopg.Connection, scope: str, engaged: bool, by: str, reason: str | None) -> None:
    if not (by.startswith("human:") or by.startswith("system:")):
        raise ValueError("switch changes are made by 'human:<name>' or 'system:<component>'")
    with conn.transaction():
        conn.execute("""insert into kill_switches (scope, engaged, reason, changed_by) values (%s, %s, %s, %s)
                        on conflict (scope) do update set engaged = excluded.engaged, reason = excluded.reason,
                                                          changed_by = excluded.changed_by""",
                     (scope, engaged, reason, by))


def engage(conn: psycopg.Connection, scope: str, *, by: str, reason: str) -> None:
    _set(conn, scope, True, by, reason)


def release(conn: psycopg.Connection, scope: str, *, by: str, reason: str | None = None) -> None:
    _set(conn, scope, False, by, reason)
