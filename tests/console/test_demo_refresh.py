"""The public demo is one shared database: a new visit must find it clean, and a visit in progress must not lose work."""
from __future__ import annotations

import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "console"), str(ROOT)]
import bootstrap  # noqa: E402
from orchestrator import approval_gate  # noqa: E402

BASE = os.environ.get("DATABASE_URL", "postgresql://ticketpilot:ticketpilot@localhost:5432/ticketpilot")


@pytest.fixture
def url(monkeypatch):
    """A throwaway database, because a refresh drops the schema."""
    name = f"tp_demo_{uuid.uuid4().hex[:8]}"
    try:
        admin = psycopg.connect(BASE, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("no database")
    admin.execute(f"create database {name}")
    monkeypatch.setenv("TICKETPILOT_DEMO_RESET", "1")
    demo = BASE.rsplit("/", 1)[0] + "/" + name
    bootstrap.load(demo)
    yield demo
    admin.execute(f"drop database {name} with (force)")
    admin.close()


def run(url, sql):
    with psycopg.connect(url, autocommit=True) as c:
        cur = c.execute(sql)
        return cur.fetchone()[0] if cur.description else None


def approve(url, age):
    """Approve through the real gate (the database refuses anything else), then backdate the decision."""
    with psycopg.connect(url) as c:
        action = c.execute("select id from proposed_actions where ticket_id='tkt_0007'").fetchone()[0]
        approval_gate.approve(c, action, approver="human:sam", approver_role="support_specialist")
    with psycopg.connect(url) as c:
        c.execute("alter table proposed_actions disable trigger user")
        c.execute(f"update proposed_actions set decided_at=now()-interval '{age}' where id=%s", (action,))
        c.execute("alter table proposed_actions enable trigger user")


STATUS = "select status from proposed_actions where ticket_id='tkt_0007'"


def test_clean_demo_is_left_alone(url):
    assert bootstrap.refresh_demo(url) is False


def test_recent_decision_is_kept(url):
    approve(url, "5 minutes")
    assert bootstrap.refresh_demo(url) is False
    assert run(url, STATUS) == "approved"


def test_old_decision_is_put_back(url):
    approve(url, "31 minutes")
    assert bootstrap.refresh_demo(url) is True
    assert run(url, STATUS) == "pending"


def test_old_kill_switch_is_released(url):
    run(url, "alter table kill_switches disable trigger user")
    run(url, "update kill_switches set engaged=true, reason='x', changed_by='human:sam', "
             "changed_at=now()-interval '31 minutes' where scope='global'")
    assert bootstrap.refresh_demo(url) is True
    assert run(url, "select engaged from kill_switches where scope='global'") is False


def test_older_snapshot_is_replaced(url):
    """The 2026-12-30 failure: new code was live on a December 8 database, with no drafts and no executor tables."""
    run(url, "comment on schema public is null")
    run(url, "drop table kill_switches cascade")
    assert bootstrap.refresh_demo(url) is True
    assert run(url, "select count(*) from kill_switches") == 2


def test_two_visitors_reload_once(url):
    approve(url, "31 minutes")
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(bootstrap.refresh_demo, [url, url])) == [False, True]


def test_never_touches_a_database_that_did_not_opt_in(url, monkeypatch):
    approve(url, "31 minutes")
    monkeypatch.delenv("TICKETPILOT_DEMO_RESET")
    assert bootstrap.refresh_demo(url) is False
    assert run(url, STATUS) == "approved"
