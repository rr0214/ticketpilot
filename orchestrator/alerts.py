"""Deadline alerts: tell the named owner before a ticket passes its reply deadline, and again if it does.

    python -m orchestrator.alerts             # what a scheduler runs, right after orchestrator.recheck (make watch)
    python -m orchestrator.alerts --dry-run

Each alert carries what the owner needs to act without opening five screens: what the AI has, what is still open, the
deadline, and the one decision or step asked for. Plain SQL and code, no model call ($0).

At most two alerts per ticket and deadline (near, overdue): the audit row (step 'alert') is the memory, so running
every few minutes never repeats one. PROPOSED defaults, pending Rebecca: "near" = the last 25% of the reply window
(config/models.yaml -> investigation.alerts), and the channel is Sam's console plus the audit trail. Nothing is
emailed or posted anywhere. P1 tickets page on-call on arrival; this is their backstop, not their pager.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import psycopg

from shared.audit import log_step
from shared.end_labels import BLOCKED, OWNER_TEXT, VERIFIED_COMPLETE
from shared.llm import Usage, model_config

from .end_state import ticket_states

LOCK_KEY = 7_401_224


@dataclass
class Alert:
    ticket_id: str
    subject: str
    stage: str              # near | overdue
    owner: str
    due_at: datetime
    have: str               # what the AI has established
    gap: str                # what is still open
    ask: str                # the next step asked of the owner

    @property
    def owner_text(self) -> str:
        return OWNER_TEXT[self.owner]


def _have_and_gap(s: dict[str, Any]) -> tuple[str, str]:
    inv, end = s["inv"] or {}, s["end"]
    if s["action_status"]:
        what = (s["action_type"] or "action").replace("_", " ")
        return s["action_rationale"] or f"A {what} is proposed.", f"The {what} is {s['action_status']}."
    facts = "; ".join(e["fact"] for e in (inv.get("evidence") or [])[:2])
    have = inv.get("root_cause") or facts or (s["reasons"] or ["Triaged and routed."])[-1]
    if end.label == BLOCKED:
        return have, f"{end.waiting_on} is still pending."
    return have, inv.get("what_is_missing") or "The customer has no reply yet."


def due_alerts(conn: psycopg.Connection, now: datetime, near_fraction: Optional[float] = None) -> list[Alert]:
    """Every ticket that is near or past its reply deadline right now, most urgent first. Read-only."""
    frac = near_fraction if near_fraction is not None else model_config("investigation")["alerts"]["near_fraction"]
    out = []
    for s in ticket_states(conn, now):
        end = s["end"]
        if not s["sla_due_at"] or s["first_responded_at"] or end is None or end.label == VERIFIED_COMPLETE:
            continue
        left = s["sla_due_at"] - now
        if left > (s["sla_due_at"] - s["created_at"]) * frac:
            continue
        have, gap = _have_and_gap(s)
        # A blocked ticket has no owner by definition, but the customer still needs a reply: that is Sam's.
        ask = end.next_step if end.owner else f"Tell the customer what we are waiting for. {end.next_step}"
        out.append(Alert(s["id"], s["subject"], "overdue" if left.total_seconds() < 0 else "near",
                         end.owner or "support", s["sla_due_at"], have, gap, ask))
    return sorted(out, key=lambda a: a.due_at)


def send(conn: psycopg.Connection, now: Optional[datetime] = None, dry_run: bool = False) -> list[Alert]:
    """Record each alert once per ticket, stage and deadline. Returns only the new ones."""
    new = []
    for a in due_alerts(conn, now or datetime.now(timezone.utc)):
        seen = conn.execute("""select 1 from audit_log where ticket_id = %s and step = 'alert' and detail->>'stage' = %s
                                 and (detail->>'due_at')::timestamptz = %s""", (a.ticket_id, a.stage, a.due_at)).fetchone()
        if seen:
            continue
        new.append(a)
        if not dry_run:
            log_step(conn, ticket_id=a.ticket_id, step="alert", actor="system:orchestrator", model=None,
                     prompt_version=None, usage=Usage(), cost_usd=0.0, latency_ms=0, outcome="escalated",
                     detail={**asdict(a), "due_at": a.due_at.isoformat(), "channel": "console"})
    return new


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    from shared import db
    conn = db.connect()
    if not conn.execute("select pg_try_advisory_lock(%s)", (LOCK_KEY,)).fetchone()[0]:
        print("another alert run is in progress", file=sys.stderr)
        return 0
    new = send(conn, dry_run=a.dry_run)
    conn.commit()
    for x in new:
        print(f"{x.ticket_id}  {x.stage:7}  {x.owner_text}: {x.ask}  (due {x.due_at:%b %d %H:%M} UTC)")
    print(f"{len(new)} new alerts", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
