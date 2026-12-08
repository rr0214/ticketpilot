"""Run the action agent on one ticket from the database and record pending proposals.

    python -m agents.triage --ticket tkt_0007      # triage first (the action agent reads the latest triage result)
    python -m agents.action --ticket tkt_0007      # propose; writes proposed_actions (pending) + audit_log
    python -m agents.action --ticket tkt_0007 --category billing_dispute --dry-run   # no triage row needed, no writes
"""
from __future__ import annotations

import argparse
import json
import sys

from shared import db, tracing

from .agent import ActionAgent
from .evidence import PostgresLedger
from .verifier import TriageContext


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--category", help="skip the triage lookup and use this category (no flags)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    tracing.init_tracing("ticketpilot-cli")
    conn = db.connect()
    t = conn.execute("select id, customer_id, subject, body from tickets where id=%s", (a.ticket,)).fetchone()
    if not t:
        print(f"ticket {a.ticket} not found", file=sys.stderr)
        return 2
    triage_id, risk = None, "high"
    if a.category:
        triage = TriageContext(a.category)
    else:
        tr = conn.execute("""select id, category, injection_flag, social_engineering_flag, risk_tier from triage_results
                             where ticket_id=%s order by created_at desc limit 1""", (a.ticket,)).fetchone()
        if not tr:
            print("no triage result yet: run `python -m agents.triage --ticket ...` or pass --category", file=sys.stderr)
            return 2
        triage_id, risk = tr[0], tr[4]
        triage = TriageContext(tr[1], tr[2], tr[3], tr[4])

    pack = PostgresLedger(conn).pack(a.ticket)
    with tracing.ticket_span(a.ticket, name="action"):
        res = ActionAgent().run(a.ticket, t[2], t[3], triage, pack)
    print(json.dumps(res.decision.model_dump(), indent=2))
    print(f"model_called={res.model_called} cost=${res.cost_usd:.5f} latency={res.latency_ms}ms", file=sys.stderr)
    if not a.dry_run:
        from .store import save
        ids = save(conn, a.ticket, t[1], res, risk, triage_id)
        conn.commit()
        print(f"pending proposals: {ids}", file=sys.stderr)
    tracing.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
