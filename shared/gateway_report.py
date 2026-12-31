"""What each model cost, per agent, and how often the backup stepped in. Reads pipeline_runs, so it costs $0.

    python -m shared.gateway_report             # last 30 days
    python -m shared.gateway_report --days 7
"""
from __future__ import annotations

import argparse

import psycopg

from .db import connect

SQL = """
select s->>'step', s->>'model', count(*), sum((s->>'cost_usd')::numeric),
       percentile_cont(0.5) within group (order by (s->>'latency_ms')::int),
       percentile_cont(0.95) within group (order by (s->>'latency_ms')::int),
       count(*) filter (where s ? 'failover'), count(*) filter (where s->>'outcome' = 'error')
from pipeline_runs p cross join lateral jsonb_array_elements(p.steps) s
where (s->>'model_called')::boolean and p.created_at > now() - make_interval(days => %s)
group by 1, 2 order by 4 desc"""


def rows(conn: psycopg.Connection, days: int) -> list[tuple]:
    return conn.execute(SQL, (days,)).fetchall()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    with connect() as conn:
        out = rows(conn, a.days)
    print(f"{'step':12} {'model that answered':22} {'tickets':>7} {'cost':>10} {'$/ticket':>10} {'p50 ms':>7} {'p95 ms':>7} {'backup':>6} {'errors':>6}")
    for step, model, n, cost, p50, p95, fo, err in out:
        print(f"{step:12} {model:22} {n:7} {cost:10.5f} {cost / n:10.5f} {p50:7.0f} {p95:7.0f} {fo:6} {err:6}")
    print(f"total ${sum(r[3] for r in out):.5f}")


if __name__ == "__main__":
    main()
