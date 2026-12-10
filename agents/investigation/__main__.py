"""Run the investigation agent on one ticket from the database and record it in the audit trail.

    python -m agents.investigation --ticket tkt_0009            # ~0.1-0.2 cents on Haiku 5.5, ~10 s
    python -m agents.investigation --ticket tkt_0009 --dry-run  # print the finding, write nothing
"""
from __future__ import annotations

import argparse
import json
import sys

from shared import db, tracing
from shared.audit import log_step

from .agent import InvestigationAgent


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m agents.investigation")
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tracing.init_tracing("ticketpilot-investigation")
    t = db.connect()
    row = t.execute("select subject, body from tickets where id = %s", (a.ticket,)).fetchone()
    t.close()
    if not row:
        print(f"no ticket {a.ticket}", file=sys.stderr)
        return 2
    with tracing.ticket_span(a.ticket, name="investigation"):
        res = InvestigationAgent(conn_factory=db.connect).investigate(a.ticket, row[0], row[1], "api_bug")
    print(json.dumps({"status": res.status, "steps": res.steps_used, "cost_usd": round(res.cost_usd, 6),
                      "latency_ms": res.latency_ms, "finding": res.finding, "verifier": res.verifier_problems,
                      "error": res.error}, indent=2, ensure_ascii=False))
    if not a.dry_run:
        with db.connect() as c:
            log_step(c, ticket_id=a.ticket, step="investigate", actor="agent:investigation", model=res.model,
                     prompt_version=res.prompt_version, usage=res.usage, cost_usd=res.cost_usd,
                     latency_ms=res.latency_ms,
                     outcome="error" if res.error else ("ok" if res.status == "found" else "escalated"),
                     detail={"status": res.status, "finding": res.finding, "steps_used": res.steps_used,
                             "verifier": res.verifier_problems, "tools": [x["tool"] for x in res.tool_calls],
                             "untrusted_text_seen": res.untrusted_text_seen, "trace_id": res.trace_id,
                             "error": res.error})
    tracing.shutdown()
    return 0 if not res.error else 1


if __name__ == "__main__":
    sys.exit(main())
