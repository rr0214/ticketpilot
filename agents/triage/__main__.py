"""Triage tickets from the database and record the results.

    python -m agents.triage --ticket tkt_0007        # one ticket
    python -m agents.triage --status new             # every untriaged ticket
"""
from __future__ import annotations

import argparse

from .agent import TriageAgent
from shared import tracing
from shared.db import connect

from .store import save


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ticket")
    g.add_argument("--status")
    args = ap.parse_args()

    tracing.init_tracing("ticketpilot-triage")  # before the first Claude call
    agent = TriageAgent()
    with connect() as conn:
        # Requester role comes from our own contacts table (trusted), never from the ticket text.
        sql = """select t.id, t.subject, t.body, coalesce(c.role, 'unknown')
                 from tickets t left join contacts c on c.id = t.contact_id
                 where {} order by t.id"""
        rows = conn.execute(sql.format("t.id = %s") if args.ticket else sql.format("t.status = %s"),
                            (args.ticket or args.status,)).fetchall()
        for tid, subject, body, role in rows:
            with tracing.ticket_span(tid):
                r = agent.triage(subject, body, role)
            save(conn, tid, r)
            if r.decision:
                d = r.decision
                print(f"{tid}  {d.category:15} {d.priority} risk={d.risk_tier:8} inj={d.injection_flag!s:5} se={d.social_engineering_flag!s:5} "
                      f"conf={d.confidence:.2f} review={d.needs_human_review!s:5} {r.latency_ms}ms ${r.cost_usd:.6f}")
            else:
                print(f"{tid}  ERROR {r.error}")
    tracing.shutdown()


if __name__ == "__main__":
    main()
