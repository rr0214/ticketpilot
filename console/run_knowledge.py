"""Demo pipeline step: run the knowledge agent on triaged tickets and record its citations in audit_log.

    python3 console/run_knowledge.py               # the 3 demo tickets
    python3 console/run_knowledge.py --all         # every triaged ticket

A stand-in for the orchestrator (orchestrator/ will own this hand-off). It reads the latest triage result for each
ticket, calls agents.knowledge unchanged, and writes one audit_log row (step 'retrieve', actor 'agent:knowledge')
whose detail holds the outcome and citation keys. The console reads that row, so opening the console stays $0.
Cost: one Haiku rerank call per ticket, well under a tenth of a cent.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "console"))

from agents.knowledge.agent import KnowledgeAgent  # noqa: E402
from console.data import DEMO_TICKETS  # noqa: E402
from shared import tracing  # noqa: E402
from shared.audit import log_step  # noqa: E402
from shared.db import connect  # noqa: E402

LATEST = """select distinct on (t.id) t.id, t.subject, t.body, r.category, r.secondary_intents,
                  coalesce(r.raw_output->>'language', 'en') as language
           from tickets t join triage_results r on r.ticket_id = t.id
           {where} order by t.id, r.created_at desc, r.id desc"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="every triaged ticket, not just the demo three")
    args = ap.parse_args()
    tracing.init_tracing("ticketpilot-knowledge")
    agent = KnowledgeAgent()
    with connect() as conn:
        if args.all:
            rows = conn.execute(LATEST.format(where="")).fetchall()
        else:
            rows = conn.execute(LATEST.format(where="where t.id = any(%s)"), (list(DEMO_TICKETS),)).fetchall()
        for tid, subject, body, category, secondary, language in rows:
            with tracing.ticket_span(tid):
                r = agent.answer(subject, body, category=category, secondary_intents=tuple(secondary or ()),
                                 language=language)
            a = r.answer
            with conn.transaction():
                log_step(conn, ticket_id=tid, step="retrieve", actor="agent:knowledge", model=r.model,
                         prompt_version=f"{r.prompt_version}@{r.prompt_sha}", usage=r.usage, cost_usd=r.cost_usd,
                         latency_ms=int(r.latency_ms.get("total", 0)),
                         outcome="error" if r.error else ("escalated" if a.outcome == "dont_know" else "ok"),
                         detail={"outcome": a.outcome, "reason": a.reason, "missing": a.missing,
                                 "citations": [{"key": c.citation_key, "relevance": c.relevance,
                                                "audience": c.audience} for c in a.chunks],
                                 "trace_id": r.trace_id, "error": r.error})
            print(f"{tid}  {a.outcome:15} {', '.join(c.citation_key for c in a.chunks) or '-':40} "
                  f"{int(r.latency_ms.get('total', 0))}ms ${r.cost_usd:.6f}")
    tracing.shutdown()


if __name__ == "__main__":
    main()
