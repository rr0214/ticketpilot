"""Run the executor, or flip a kill switch.

    python -m executor                          # execute everything approved, once
    python -m executor --action 7               # one proposal
    python -m executor --loop 5                 # keep polling every 5 s (a worker)
    python -m executor status                   # kill switches + in-flight executions
    python -m executor engage action:refund --by human:sam --reason "INC-42 double posting"
    python -m executor release action:refund --by human:sam
    python -m executor --crash-at after_provider_call   # tests only: SIGKILL itself at that point
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from shared import db

from . import switches
from .runner import CRASH_POINTS, Executor


def _status(conn) -> int:
    with conn.transaction():
        for scope, s in switches.states(conn).items():
            state = "ENGAGED" if s["engaged"] else "off"
            print(f"switch {scope:<16} {state:<8} {s['changed_by']} {s['reason'] or ''}")
        rows = conn.execute("""select proposed_action_id, status, attempts, provider_ref, replayed, last_error
                               from action_executions order by started_at desc limit 20""").fetchall()
    for r in rows:
        print(f"action {r[0]:<5} {r[1]:<12} attempts={r[2]} ref={r[3]} replayed={r[4]} {r[5] or ''}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m executor")
    ap.add_argument("command", nargs="?", default="run", choices=("run", "status", "engage", "release"))
    ap.add_argument("scope", nargs="?", help="global or action:<type> (engage/release)")
    ap.add_argument("--by", help="human:<name> (release needs a human)")
    ap.add_argument("--reason")
    ap.add_argument("--action", type=int)
    ap.add_argument("--loop", type=float, help="poll every N seconds until interrupted")
    ap.add_argument("--crash-at", choices=CRASH_POINTS, help=argparse.SUPPRESS)
    a = ap.parse_args()
    conn = db.connect()
    conn.autocommit = True
    if a.command == "status":
        return _status(conn)
    if a.command in ("engage", "release"):
        if not a.scope or not a.by:
            ap.error("engage/release need a scope and --by")
        if a.command == "engage":
            switches.engage(conn, a.scope, by=a.by, reason=a.reason or "")
        else:
            switches.release(conn, a.scope, by=a.by, reason=a.reason)
        return _status(conn)
    ex = Executor(conn, crash_at=a.crash_at)
    while True:
        for o in ex.run_once(action_id=a.action):
            print(json.dumps({"action_id": o.action_id, "ticket_id": o.ticket_id, "status": o.status, **o.detail},
                             default=str))
        if not a.loop:
            return 0
        time.sleep(a.loop)


if __name__ == "__main__":
    sys.exit(main())
