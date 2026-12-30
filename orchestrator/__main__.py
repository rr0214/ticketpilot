"""Run the whole pipeline on tickets from the database and persist everything.

    python -m orchestrator --ticket tkt_0007          # one ticket
    python -m orchestrator --status new               # every new ticket (what console-seed runs)
    python -m orchestrator --ticket tkt_0007 --dry-run   # no writes (proposals are not saved)
    python -m orchestrator --status new --drafter stub   # force the no-LLM drafting stub
"""
from __future__ import annotations

import argparse
import sys

from shared import db, tracing

from .pipeline import Orchestrator, TicketIn


TICKET_SQL = """select t.id, t.subject, t.body, coalesce(c.role, 'unknown'), t.customer_id
                from tickets t left join contacts c on c.id = t.contact_id where {} order by t.id"""


def build(conn, drafter: str = "auto", investigator: str = "auto") -> Orchestrator:
    """The production wiring: evidence and lookups read this database, bound to the sender's own account."""
    from agents.action.evidence import PostgresLedger
    from agents.investigation.tools import PostgresTools
    ledger = PostgresLedger(conn)
    # Lookups are bound to the sender's customer id from our tickets table, never to an id in the ticket text.
    return Orchestrator.default(ledger=lambda t: ledger.pack(t.ticket_id), drafter=drafter,
                                investigation_tools=lambda t: PostgresTools(t.customer_id), investigator=investigator)


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ticket")
    g.add_argument("--status")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--drafter", choices=("auto", "stub", "real"), default="auto")
    ap.add_argument("--investigator", choices=("auto", "off"), default="auto",
                    help="off = skip the investigation loop (no lookups, $0)")
    a = ap.parse_args()

    tracing.init_tracing("ticketpilot-orchestrator")
    conn = db.connect()
    orch = build(conn, a.drafter, a.investigator)
    # Requester role comes from our contacts table (trusted), never from the ticket text.
    rows = conn.execute(TICKET_SQL.format("t.id = %s" if a.ticket else "t.status = %s"),
                        (a.ticket or a.status,)).fetchall()
    conn.commit()
    if not rows:
        print("no matching tickets", file=sys.stderr)
        return 2
    from .store import save
    total = 0.0
    for tid, subject, body, role, customer in rows:
        with tracing.ticket_span(tid, name="pipeline"):
            run = orch.run(TicketIn(tid, subject, body, role, customer))
        total += run.cost_usd
        steps = " ".join(f"{s.step}=${s.cost_usd:.5f}/{s.latency_ms}ms" for s in run.steps)
        print(f"{tid}  {run.route:19} ${run.cost_usd:.5f} {run.latency_ms}ms  [{steps}]  {'; '.join(run.route_reasons)}")
        if not a.dry_run:
            save(conn, run)
            conn.commit()
    print(f"{len(rows)} tickets, ${total:.5f} total, ${total / len(rows):.5f} per ticket", file=sys.stderr)
    tracing.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
