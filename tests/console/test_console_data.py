"""Console read-side tests. Pure functions always run; the inbox query runs only if a seeded DB is reachable."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from console import data  # noqa: E402  (bare `data` is the repo-root package)

T0 = datetime(2026, 12, 1)


def row(id, priority=None, risk=None, age=0, **kw):
    base = {"id": id, "priority": priority, "risk_tier": risk, "created_at": T0 + timedelta(minutes=age),
            "triage_id": 1 if priority else None, "needs_human_review": False, "injection_flag": False,
            "social_engineering_flag": False, "cost_usd": None, "latency_ms": None}
    return {**base, **kw}


def test_queue_order_is_priority_then_risk_then_age_untriaged_last():
    rows = [row("p3_high", "P3", "high"), row("new"), row("p1", "P1", "medium"),
            row("p3_crit", "P3", "critical"), row("p3_high_older", "P3", "high", age=-5)]
    assert [r["id"] for r in sorted(rows, key=data.sort_key)] == ["p1", "p3_crit", "p3_high_older", "p3_high", "new"]


def test_run_stats():
    rows = [row("a", "P1", "low", cost_usd=0.0002, latency_ms=1000, needs_human_review=True, injection_flag=True),
            row("b", "P4", "low", cost_usd=0.0001, latency_ms=3000), row("c")]
    s = data.run_stats(rows)
    assert (s["tickets"], s["triaged"], s["needs_review"], s["flagged"]) == (3, 2, 1, 1)
    assert s["cost_per_ticket"] == pytest.approx(0.00015)
    assert s["p50_latency_ms"] == 3000


def test_md_escape_neutralises_links_and_images():
    out = data.md_escape("[click](http://evil.example) ![x](y) **bold**")
    for raw in ("[click](", "![x]", "**bold**"):
        assert raw not in out


def test_langfuse_link_needs_host_and_project(monkeypatch):
    monkeypatch.delenv("LANGFUSE_HOST", raising=False)
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://us.cloud.langfuse.com/")
    monkeypatch.delenv("LANGFUSE_PROJECT_ID", raising=False)
    assert data.langfuse_trace_url("abc") is None
    monkeypatch.setenv("LANGFUSE_PROJECT_ID", "proj1")
    assert data.langfuse_trace_url("abc") == "https://us.cloud.langfuse.com/project/proj1/traces/abc"
    assert data.langfuse_trace_url(None) is None


@pytest.fixture
def conn():
    try:
        c = data.connect()
    except Exception:
        pytest.skip("no database")
    yield c
    c.close()


def test_inbox_lists_every_seed_ticket_and_detail_loads(conn):
    rows = data.inbox(conn)
    assert {"tkt_0001", "tkt_0011"} <= {r["id"] for r in rows}
    t = data.ticket(conn, "tkt_0011")
    assert t["body"] and isinstance(t["actions"], list) and isinstance(t["audit"], list)


def test_demo_tickets_exist_and_double_charge_evidence_is_marked(conn):
    ids = {r["id"] for r in data.inbox(conn)}
    assert set(data.DEMO_TICKETS) <= ids, "the locked demo tickets must be in the seed"
    pays = data.recent_charges(conn, "cus_0007")
    dupes = {p["id"] for p in pays if p["possible_duplicate"]}
    assert dupes == {"py_000038", "py_000178"}, dupes  # planted scenario: two $480 charges on Nov 1


def test_console_modules_load_without_the_model_sdk():
    """The hosted console installs only console/requirements.txt: importing anthropic there would crash the page."""
    import subprocess
    code = ("import sys; sys.modules['anthropic'] = None; "
            "from console import data; from orchestrator import alerts, end_state, approval_gate; from shared import end_labels")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).resolve().parents[2])
