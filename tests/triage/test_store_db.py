"""triage_results + audit_log writes against the real schema. Skips when no database is reachable."""
import pytest

from agents.triage.agent import TriageResult
from agents.triage.guardrails import apply_guardrails
from shared.llm import Usage

from .test_agent_offline import sample

psycopg = pytest.importorskip("psycopg")


@pytest.fixture
def conn():
    from shared.db import connect
    try:
        c = connect()
    except psycopg.OperationalError:
        pytest.skip("no database")
    yield c
    c.rollback()
    c.close()


def test_success_writes_result_and_audit(conn):
    raw = sample()
    r = TriageResult(apply_guardrails(raw, "charged twice"), raw, "claude-haiku-5-5", "triage_v1", "abc", 412,
                     Usage(100, 0, 1200, 80), 0.0000622)
    from agents.triage.store import save
    tid = save(conn, "tkt_0007", r)
    row = conn.execute("select category, priority, risk_tier, prompt_version from triage_results where id=%s", (tid,)).fetchone()
    assert row == ("billing_dispute", "P3", "high", "triage_v1@abc")
    a = conn.execute("select input_tokens, cached_input_tokens, output_tokens, latency_ms, outcome, cost_usd::float "
                     "from audit_log where ticket_id='tkt_0007' and step='triage' order by id desc limit 1").fetchone()
    assert a == (100, 1200, 80, 412, "ok", 0.000062)


def test_failure_is_audited_without_a_result(conn):
    from agents.triage.store import save
    r = TriageResult(None, None, "claude-haiku-5-5", "triage_v1", "abc", 9000, error="stop_reason=refusal")
    assert save(conn, "tkt_0011", r) is None
    assert conn.execute("select outcome from audit_log where ticket_id='tkt_0011' order by id desc limit 1").fetchone()[0] == "error"


def test_schema_rejects_injection_without_review(conn):
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("""insert into triage_results (ticket_id, category, risk_tier, priority, injection_flag, confidence,
                        model, prompt_version, needs_human_review) values
                        ('tkt_0011','billing_dispute','high','P2',true,0.9,'m','v',false)""")
