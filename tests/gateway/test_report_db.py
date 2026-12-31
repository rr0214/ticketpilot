"""A failover is saved with the ticket and shows up in the cost report. Rolled back; skips without a database."""
import pytest

from orchestrator.store import save
from shared.gateway_report import rows
from tests.orchestrator.fakes import FakeTriage, decision
from tests.orchestrator.test_store_db import _run, conn  # noqa: F401 (conn is a fixture)


def test_failover_is_persisted_and_reported(conn):  # noqa: F811
    run = _run(FakeTriage(decision("billing_dispute", "P3", "high")))
    t = next(s for s in run.steps if s.step == "triage")
    t.model, t.failover = "claude-sonnet-5-6", "OverloadedError 529"
    rid = save(conn, run)
    saved = conn.execute("select steps from pipeline_runs where id=%s", (rid,)).fetchone()[0]
    assert next(s for s in saved if s["step"] == "triage")["failover"] == "OverloadedError 529"
    mine = [r for r in rows(conn, 1) if r[0] == "triage" and r[1] == "claude-sonnet-5-6"]
    assert mine and mine[0][6] >= 1
