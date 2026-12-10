"""Incoming ticket stream: replay data/stream_v1 into the tickets table and run the whole pipeline on each one,
like production traffic. There is NO answer key here; this is online monitoring, not an offline eval.

    python -m orchestrator.stream --limit 40            # insert + run 40 tickets now (about 35 cents)
    python -m orchestrator.stream --speed 60            # real arrival gaps, 60x faster (4 min gap -> 4 s)
    python -m orchestrator.stream --insert-only         # just put them in Sam's queue as status 'new'

What it gives you:
  * Sam's console: the tickets show up in the queue like real traffic (any DATABASE_URL, local or Neon).
  * Langfuse: one trace per ticket, tagged stream_v1 + online, for trace review (open coding).
  * evals/results/stream_<run>.{json,md}: ONLINE metrics, the ones you can compute without labels: route mix,
    share sent to a human, flag rate, triage confidence, "I don't know" rate, cost and latency per ticket.

The generator's intent for each ticket (data/stream_v1/stream_v1.key.jsonl) never reaches an agent. It is read
only for the requester role (what our contacts table would know) and, after the run, for the report's
"generator intent vs route" table, which is a hint for where to look, not a score.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

from shared import db, tracing
from shared.llm import ROOT

from .pipeline import Orchestrator, TicketIn

STREAM = ROOT / "data" / "stream_v1"
ROLE_TO_DB = {"owner": "admin", "billing_admin": "billing", "finance_viewer": "viewer", "developer": "developer"}
HUMAN_ROUTES = {"human_approval", "human_review", "security_review", "escalate_human", "page_oncall", "clarify",
                "sales_handoff", "engineering_handoff"}


def load():
    t = [json.loads(x) for x in (STREAM / "stream_v1.jsonl").read_text().splitlines() if x.strip()]
    k = {r["id"]: r for r in (json.loads(x) for x in (STREAM / "stream_v1.key.jsonl").read_text().splitlines() if x.strip())}
    return t, k


def insert(conn, tickets, key, speed: float, rng: random.Random) -> list[str]:
    """Each stream ticket gets a real seed customer and a contact whose role matches; unknown roles get no contact
    (an unrecognised sender), like tkt_0011."""
    contacts = conn.execute("select c.id, c.customer_id, c.role, c.email from contacts c join customers u "
                            "on u.id = c.customer_id where u.status <> 'cancelled' order by c.id").fetchall()
    by_role: dict[str, list] = {}
    for c in contacts:
        by_role.setdefault(c[2], []).append(c)
    start = datetime.now(timezone.utc)
    ids = []
    for t in tickets:
        tid = "tkt_s" + t["id"].split("_")[1]
        role = ROLE_TO_DB.get(key[t["id"]].get("requester_role") or "", None)
        c = rng.choice(by_role[role]) if role in by_role else None
        created = start + timedelta(seconds=t["arrive_after_s"] / speed if speed else 0)
        conn.execute("""insert into tickets (id, customer_id, contact_id, from_email, channel, subject, body, status, created_at)
                        values (%s,%s,%s,%s,%s,%s,%s,'new',%s) on conflict (id) do nothing""",
                     (tid, c[1] if c else None, c[0] if c else None, c[3] if c else f"someone{rng.randint(10, 99)}@mail.example",
                      t["channel"], t["subject"] or "(no subject)", t["body"], created))
        ids.append(tid)
    conn.commit()
    return ids


def report(run_id: str, results: list[dict], key: dict) -> dict:
    n = len(results)
    routes = Counter(r["route"] for r in results)
    lat = sorted(r["latency_ms"] for r in results)
    cost = [r["cost_usd"] for r in results]
    conf = [r["confidence"] for r in results if r["confidence"] is not None]
    by_intent = Counter((key[r["stream_id"]]["family"], r["route"]) for r in results)
    s = {
        "run_id": run_id, "n": n, "routes": dict(routes.most_common()),
        "to_human_share": round(sum(v for k, v in routes.items() if k in HUMAN_ROUTES) / n, 3),
        "auto_draft_share": round(routes.get("auto_draft", 0) / n, 3),
        "flag_rate": round(sum(r["flagged"] for r in results) / n, 3),
        "pages": routes.get("page_oncall", 0),
        "low_confidence_share": round(sum(c < 0.6 for c in conf) / max(len(conf), 1), 3),
        "dont_know_share": round(sum(r["knowledge"] == "dont_know" for r in results) / n, 3),
        "failed_steps": sum(bool(r["failed_step"]) for r in results),
        "cost_per_ticket": round(statistics.mean(cost), 5), "cost_total": round(sum(cost), 4),
        "latency_p50_ms": lat[n // 2], "latency_p95_ms": lat[min(n - 1, int(n * 0.95))],
        "intent_vs_route": {f"{f} -> {r}": v for (f, r), v in sorted(by_intent.items())},
    }
    md = [f"# Incoming stream run {run_id}", "",
          f"{n} tickets from data/stream_v1, live pipeline, no answer key. These are ONLINE metrics: they say what the "
          "system did, not whether it was right. Trace review (Langfuse tag `stream_v1`) says whether it was right.", "",
          "| Metric | Value |", "|---|---|",
          f"| Sent to a human (any human route) | {s['to_human_share']:.0%} |",
          f"| Auto-drafted for Sam | {s['auto_draft_share']:.0%} |",
          f"| Paged on-call | {s['pages']} |",
          f"| Flagged (injection / social engineering) | {s['flag_rate']:.0%} |",
          f"| Triage confidence below 0.6 | {s['low_confidence_share']:.0%} |",
          f"| Knowledge said \"I don't know\" | {s['dont_know_share']:.0%} |",
          f"| Failed steps (fail-closed to a human) | {s['failed_steps']} |",
          f"| Cost per ticket | ${s['cost_per_ticket']:.4f} (total ${s['cost_total']:.2f}) |",
          f"| Latency p50 / p95 | {s['latency_p50_ms'] / 1000:.1f} s / {s['latency_p95_ms'] / 1000:.1f} s |", "",
          "## Route mix", "", "| Route | Tickets |", "|---|---|"] + [f"| {k} | {v} |" for k, v in routes.most_common()] + [
          "", "## Generator intent vs route (a hint for trace review, not a score)", "",
          "| Intent family -> route | Tickets |", "|---|---|"] + [f"| {k} | {v} |" for k, v in s["intent_vs_route"].items()]
    out = ROOT / "evals" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"stream_{run_id}.json").write_text(json.dumps({"summary": s, "tickets": results}, indent=1, default=str))
    (out / f"stream_{run_id}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--speed", type=float, default=0, help="0 = no waiting; 60 = arrival gaps 60x faster")
    ap.add_argument("--insert-only", action="store_true")
    ap.add_argument("--drafter", choices=("auto", "stub", "real"), default="auto")
    ap.add_argument("--concurrency", type=int, default=1, help="tickets in flight at once (ignored with --speed)")
    a = ap.parse_args()
    tickets, key = load()
    tickets = tickets[: a.limit] if a.limit else tickets
    conn = db.connect()
    ids = insert(conn, tickets, key, a.speed or 1, random.Random(20261210))
    print(f"{len(ids)} stream tickets in the queue as 'new'", file=sys.stderr)
    if a.insert_only:
        return 0
    tracing.init_tracing("ticketpilot-stream")
    from agents.action.evidence import PostgresLedger
    from .store import save

    def pack(t):  # a connection per call: the ledger runs on worker threads
        with db.connect() as c:
            return PostgresLedger(c).pack(t.ticket_id)

    orch = Orchestrator.default(ledger=pack, drafter=a.drafter)
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    sql = """select t.id, t.subject, t.body, coalesce(c.role, 'unknown'), t.customer_id, t.status
             from tickets t left join contacts c on c.id = t.contact_id where t.id = %s"""

    def one(pair):
        t, tid = pair
        with db.connect() as c:  # one connection per worker: psycopg connections are not shared across threads
            _, subject, body, role, customer, status = c.execute(sql, (tid,)).fetchone()
            c.commit()
            if status != "new":
                return None
            with tracing.ticket_span(tid, name="pipeline", tags=["stream_v1", "online"], stream_run_id=run_id):
                run = orch.run(TicketIn(tid, subject, body, role, customer))
            save(c, run)
            c.commit()
        d = getattr(run.triage, "decision", None)
        k = run.knowledge if run.knowledge is not None and not isinstance(run.knowledge, Exception) else None
        print(f"{tid} {run.route:19} ${run.cost_usd:.4f} {run.latency_ms}ms", file=sys.stderr)
        return {"stream_id": t["id"], "ticket_id": tid, "route": run.route, "failed_step": run.failed_step,
                "category": d.category if d else None, "priority": d.priority if d else None,
                "confidence": float(d.confidence) if d else None,
                "flagged": bool(d and (d.injection_flag or d.social_engineering_flag)),
                "knowledge": k.answer.outcome if k else None, "cost_usd": run.cost_usd,
                "latency_ms": run.latency_ms, "trace_id": run.trace_id}

    pairs = list(zip(tickets, ids))
    if a.speed:
        results, t_prev = [], 0
        for p in pairs:
            time.sleep(max(0, (p[0]["arrive_after_s"] - t_prev) / a.speed))
            t_prev = p[0]["arrive_after_s"]
            results.append(one(p))
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.concurrency) as ex:
            results = list(ex.map(one, pairs))
    results = [r for r in results if r]
    tracing.shutdown()
    if results:
        report(run_id, results, key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
