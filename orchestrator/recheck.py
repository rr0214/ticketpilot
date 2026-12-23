"""Look again at tickets that ended "blocked", but only when looking again can help.

    python -m orchestrator.recheck            # what a scheduler runs (make watch, proposed: every 15 minutes)
    python -m orchestrator.recheck --dry-run  # show what would happen, change nothing

Running the same check on the same records gives the same answer, so this never re-asks the model "just in case".
For each blocked ticket it reads ONE row, the record the ticket waits on ($0, no model call):

  still pending, before the deadline   -> wait, do nothing
  still pending, past the deadline     -> escalate to a named team
  settled                              -> run the whole pipeline again. The whole pipeline, not just the
                                          investigation: a charge that has now succeeded can be a real duplicate,
                                          which the action agent must see (POL-004 section 2)

A ticket a person already acted on is left alone. Each settled or given-up check writes one audit row (step
'recheck'); "still waiting" writes nothing, so a frequent schedule does not flood the append-only log. Limits live in
config/models.yaml -> investigation.recheck.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import psycopg

from shared.audit import log_step
from shared.end_labels import UNSETTLED, deadline
from shared.llm import Usage, model_config

from .end_state import CURRENT

LOCK_KEY = 7_401_223   # one recheck at a time: two overlapping runs would pay for the same pipeline run twice

# CURRENT matters here: without it, a rerun that no longer needs the investigation would leave the old "blocked" row
# looking current, and the ticket would be run again, and paid for, on every check.
# proposed_actions: once a person has decided anything on the ticket, it is theirs.
WAITING_SQL = f"""
select a.ticket_id, a.created_at, a.detail->>'waiting_on', a.detail->>'waiting_kind', t.customer_id,
       (select count(*) from audit_log b where b.ticket_id = a.ticket_id and b.step = 'investigate'
          and b.detail->>'status' = 'blocked')
from audit_log a join tickets t on t.id = a.ticket_id
where a.step = 'investigate' and a.detail->>'status' = 'blocked' and {CURRENT} and t.status <> 'resolved'
  and not exists (select 1 from audit_log g where g.ticket_id = a.ticket_id and g.step = 'recheck' and g.id > a.id
                    and g.detail->>'status' = 'gave_up')
  and not exists (select 1 from proposed_actions p where p.ticket_id = a.ticket_id and p.status <> 'pending')
order by a.ticket_id"""


@dataclass
class Check:
    ticket_id: str
    waiting_on: str
    verdict: str          # waiting | settled | gave_up
    record_status: str
    why: str


def record_status(conn: psycopg.Connection, kind: Optional[str], record_id: str, customer_id: str) -> str:
    """Current status of the one record, scoped to the sender's own account. 'missing' if it is gone."""
    table, col = ("webhook_events", "delivery_status") if kind == "webhook_event" else ("payments", "status")
    r = conn.execute(f"select {col} from {table} where id = %s and customer_id = %s", (record_id, customer_id)).fetchone()
    return r[0] if r else "missing"


def check_all(conn: psycopg.Connection, cfg: dict, now: Optional[datetime] = None) -> list[Check]:
    now = now or datetime.now(timezone.utc)
    out = []
    for tid, since, rec, kind, customer, runs in conn.execute(WAITING_SQL).fetchall():
        st = record_status(conn, kind, rec, customer)
        end = deadline(kind, since, cfg)
        if st not in UNSETTLED:
            if runs >= cfg["max_runs"]:
                out.append(Check(tid, rec, "gave_up", st, f"blocked {runs} times: a person takes it"))
            else:
                out.append(Check(tid, rec, "settled", st, f"{rec} is now {st}: running the ticket again"))
        elif now > end:
            out.append(Check(tid, rec, "gave_up", st, f"{rec} still {st} after the {end:%b %d %H:%M} UTC deadline"))
        else:
            out.append(Check(tid, rec, "waiting", st, f"{rec} still {st}, gives up {end:%b %d %H:%M} UTC"))
    return out


def _log(conn: psycopg.Connection, c: Check) -> None:
    log_step(conn, ticket_id=c.ticket_id, step="recheck", actor="system:orchestrator", model=None, prompt_version=None,
             usage=Usage(), cost_usd=0.0, latency_ms=0, outcome="escalated" if c.verdict == "gave_up" else "ok",
             detail={"status": c.verdict, "waiting_on": c.waiting_on, "record_status": c.record_status, "reason": c.why})


def recheck(conn: psycopg.Connection, run_ticket: Callable[[str], Any], save: Callable[[psycopg.Connection, Any], Any],
            cfg: Optional[dict] = None, now: Optional[datetime] = None, dry_run: bool = False) -> list[Check]:
    """run_ticket(id) runs the pipeline and returns the run; save(conn, run) stores it. An agent failure inside the
    run already routes to a person (the orchestrator fails closed), so a settled ticket is run once, not in a loop."""
    cfg = cfg or model_config("investigation")["recheck"]
    checks = check_all(conn, cfg, now)
    if dry_run:
        return checks
    for c in checks:
        if c.verdict == "waiting":
            continue
        run = run_ticket(c.ticket_id) if c.verdict == "settled" else None
        with conn.transaction():      # why it ran again and what came out land together, or not at all
            _log(conn, c)
            if run is not None:
                save(conn, run)
    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    from shared import db, tracing

    from .__main__ import TICKET_SQL, build
    from .pipeline import TicketIn
    from .store import save
    conn = db.connect()
    if not conn.execute("select pg_try_advisory_lock(%s)", (LOCK_KEY,)).fetchone()[0]:
        print("another recheck is running", file=sys.stderr)
        return 0
    conn.commit()
    orch = None

    def run_ticket(ticket_id: str) -> Any:
        nonlocal orch
        if orch is None:      # built only if something settled: a quiet check needs no model key
            tracing.init_tracing("ticketpilot-orchestrator")
            orch = build(conn)
        row = conn.execute(TICKET_SQL.format("t.id = %s"), (ticket_id,)).fetchone()
        conn.commit()
        with tracing.ticket_span(ticket_id, name="pipeline"):
            return orch.run(TicketIn(*row))

    checks = recheck(conn, run_ticket, save, dry_run=a.dry_run)
    conn.commit()
    for c in checks:
        print(f"{c.ticket_id}  {c.verdict:8}  {c.why}")
    print(f"{len(checks)} blocked tickets checked, {sum(c.verdict == 'settled' for c in checks)} run again, "
          f"{sum(c.verdict == 'gave_up' for c in checks)} handed to a person", file=sys.stderr)
    tracing.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
