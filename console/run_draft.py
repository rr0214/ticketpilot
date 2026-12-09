"""Demo pipeline step: run the drafting agent on triaged tickets and record each draft in audit_log.

    python3 console/run_draft.py               # the 3 demo tickets
    python3 console/run_draft.py --all         # every triaged ticket

A stand-in for the orchestrator, like run_knowledge.py. It builds a DraftRequest from the latest triage row, the
latest knowledge row (step 'retrieve') and the ticket's pending proposals, calls agents.drafting unchanged, and
writes one audit_log row (step 'draft', actor 'agent:drafting') whose detail holds the draft. The console reads that
row, so opening the console stays $0. Cost: one Sonnet 5.5 call per drafted ticket, about $0.006.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "console"))

from agents.drafting.agent import DraftingAgent  # noqa: E402
from agents.drafting.evals.build_upstream import chunk_index  # noqa: E402
from agents.drafting.schema import DraftRequest  # noqa: E402
from data import DEMO_TICKETS  # noqa: E402
from shared import tracing  # noqa: E402
from shared.audit import log_step  # noqa: E402
from shared.db import connect  # noqa: E402

LATEST = """select distinct on (t.id) t.id, t.subject, t.body, r.category, r.priority, r.risk_tier, r.secondary_intents,
                  r.injection_flag, r.social_engineering_flag, coalesce(r.raw_output->>'language', 'en') as language,
                  c.role as requester_role
           from tickets t join triage_results r on r.ticket_id = t.id
           left join contacts c on lower(c.email) = lower(t.from_email)
           {where} order by t.id, r.created_at desc, r.id desc"""


def route_of(category: str, flagged: bool, has_proposal: bool) -> str:
    """The orchestrator owns routing; this mirrors its rules for the demo only."""
    if flagged:
        return "human_review"
    if category == "outage":
        return "page_oncall"
    return "human_approval" if has_proposal else ("auto_draft" if category == "how_to" else "human_review")


def build_request(conn, row, idx) -> DraftRequest:
    tid, subject, body, category, priority, risk, secondary, inj, se, language, role = row
    k = conn.execute("""select detail from audit_log where ticket_id = %s and step = 'retrieve'
                        order by created_at desc, id desc limit 1""", (tid,)).fetchone()
    kd = k[0] if k else {"outcome": "dont_know", "citations": [], "missing": "knowledge step has not run"}
    props = conn.execute("""select action_type, params, amount_cents, currency, required_approver_roles
                            from proposed_actions where ticket_id = %s and status = 'pending'""", (tid,)).fetchall()
    proposals = [{"tool": a, "amount": (c / 100 if c is not None else None), "currency": cur,
                  "required_approver_roles": list(roles or []), "args": dict(p or {})}
                 for a, p, c, cur, roles in props]
    return DraftRequest(
        ticket_id=tid, subject=subject, body=body, language=language, category=category, priority=priority,
        risk_tier=risk, secondary_intents=list(secondary or []), route=route_of(category, inj or se, bool(proposals)),
        knowledge_outcome=kd["outcome"], knowledge_missing=kd.get("missing", ""),
        chunks=[idx[c["key"]] for c in kd.get("citations", []) if c["key"] in idx],
        action_decision="propose" if proposals else None, proposals=proposals, requester_role=role,
        injection_flag=bool(inj), social_engineering_flag=bool(se))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="every triaged ticket, not just the demo three")
    args = ap.parse_args()
    tracing.init_tracing("ticketpilot-drafting")
    agent, idx = DraftingAgent(), chunk_index()
    with connect() as conn:
        where = "" if args.all else "where t.id = any(%s)"
        rows = conn.execute(LATEST.format(where=where), () if args.all else (list(DEMO_TICKETS),)).fetchall()
        for row in rows:
            req = build_request(conn, row, idx)
            with tracing.ticket_span(req.ticket_id):
                r = agent.draft(req)
            d = r.draft
            outcome = "error" if r.error else ("escalated" if d is None else ("blocked" if r.blocked else "ok"))
            with conn.transaction():
                log_step(conn, ticket_id=req.ticket_id, step="draft", actor="agent:drafting", model=r.model,
                         prompt_version=f"{r.prompt_version}@{r.prompt_sha}", usage=r.usage, cost_usd=r.cost_usd,
                         latency_ms=r.latency_ms, outcome=outcome,
                         detail={"draft": d.model_dump() if d else None, "blocked": r.blocked,
                                 "skipped_reason": r.skipped_reason, "model_called": r.model_called,
                                 "trace_id": r.trace_id, "error": r.error})
            print(f"{req.ticket_id}  {outcome:8} {(d.mode if d else '-'):8} {', '.join(d.citations) if d else r.skipped_reason[:50]:45} "
                  f"{r.latency_ms}ms ${r.cost_usd:.5f}")
    tracing.shutdown()


if __name__ == "__main__":
    main()
