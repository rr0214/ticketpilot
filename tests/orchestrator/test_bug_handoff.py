"""Bug handoff: is it ours, is it already logged, who counts, and what we promise. No model calls."""
import re
from datetime import date, datetime, timedelta, timezone

import pytest

from agents.investigation.schema import EvidenceItem, Finding, InvestigationResult
from orchestrator import bug_handoff as bh
from orchestrator.bug_match import Signature, gate, match, signature
from orchestrator.end_state import end_labels
from orchestrator.pipeline import PipelineRun, TicketIn
from orchestrator.store import save

from .fakes import FakeTriage, decision

psycopg = pytest.importorskip("psycopg")
CODE = "credit_note_tax_mismatch"
BUG = {"id": "ENG-1", "area": "credit_notes", "error_code": CODE, "http_status": "500", "kb_refs": [],
       "title": "Credit notes fail with two tax rates", "summary": "500 when the invoice has two tax rates"}


# ------------------------------------------------------------------------------------------------ is it our bug?
@pytest.mark.parametrize("kw,verdict", [
    (dict(status="found", owner="engineering"), "maybe"),
    (dict(status="inconclusive", owner="engineering"), "maybe"),
    (dict(status="budget_exhausted", owner=None), "maybe"),
    (dict(status="found", owner="merchant"), "not_a_bug"),                                       # GS-034: old API key
    (dict(status="inconclusive", owner="merchant"), "maybe"),                                    # a guess is not a "no"
    (dict(status="found", owner="merchant", text="upgraded ledgerly-node to 5.0"), "maybe"),     # GS-037: our SDK
    (dict(status="found", owner="merchant", proposals=1), "not_a_bug"),                          # a replay waits for Sam
    (dict(status="blocked", owner="engineering"), "skip"),
    (dict(status="found", owner="engineering", flagged=True), "skip"),
    (dict(status="found", owner="engineering", failed=True), "skip"),
    (dict(status="found", owner="engineering", priority="P1"), "skip"),                          # tkt_0010: on-call has it
    (dict(status="found", owner="billing_team", category="billing_dispute"), "skip"),
    (dict(status="found", owner="engineering", category="billing_dispute"), "maybe")])
def test_gate(kw, verdict):
    base = dict(category="api_bug", priority="P3", flagged=False, failed=False, proposals=0, text="x")
    assert gate(**{**base, **kw}).verdict == verdict


# ------------------------------------------------------------------------------------------------ already logged?
def sig(subject="Credit notes fail", body=f"POST /v1/credit_notes returns 500 {CODE}", code=CODE, ev=()):
    return signature(subject, body, code, ev)


def test_same_area_and_specific_code_is_a_clear_match():
    assert match(sig(), [BUG]).kind == "clear"


def test_a_bare_status_or_generic_code_never_links_by_itself():
    for code in ("500", "internal_error", "TypeError", None):
        s = sig(body=f"POST /v1/credit_notes returns 500 {code}", code=code)
        assert s.error_code is None
        assert match(s, [{**BUG, "error_code": s.error_code}]).kind != "clear"


def test_code_that_is_not_in_the_ticket_is_ignored():
    assert sig(body="credit notes fail", code=CODE).error_code is None        # triage made it up


def test_two_bugs_with_the_same_code_or_a_different_area_go_to_sam():
    assert match(sig(), [BUG, {**BUG, "id": "ENG-2"}]).kind == "unsure"
    assert match(sig(), [{**BUG, "area": "invoices"}]).kind == "unsure"


def test_a_bug_a_person_ruled_out_is_never_offered_again():
    assert match(sig(), [BUG], ["ENG-1"]).kind == "new"


def test_known_issue_cited_as_evidence_is_offered_not_linked():
    ki = {**BUG, "id": "ENG-4471", "area": "webhooks", "error_code": None, "kb_refs": ["KI-001", "TS-002"]}
    m = match(signature("Webhooks stopped", "since annual", None, ["evt_000147", "TS-002§2"]), [ki, BUG])
    assert (m.kind, m.candidates, m.strong) == ("unsure", ["ENG-4471"], True)


# ------------------------------------------------------------------------------------------------ the reply
FIX_PROMISE = re.compile(r"(fix|resolv|solv)\w*[^.]{0,30}\b(by|within|in|on)\b\s+(\d|mon|tue|wed|thu|fri|tomorrow|next)", re.I)


def test_reply_promises_an_update_never_a_fix_date():
    r = bh.reply("ENG-4472", "en", date(2026, 12, 30))
    assert "ENG-4472" in r and "update by Wednesday, December 30" in r and "do not have a fix date" in r
    assert not FIX_PROMISE.search(r) and FIX_PROMISE.search("It will be fixed by Friday.")
    es = bh.reply("ENG-4472", "es-MX", date(2026, 12, 30))
    assert "miércoles 30 de diciembre" in es and "no tenemos una fecha de solución" in es


def test_update_day_skips_the_weekend():
    assert bh.update_day(date(2026, 12, 31), 2) == date(2027, 1, 4)           # Thursday -> Monday


# ------------------------------------------------------------------------------------------------ spike
def test_spike_counts_customers_not_tickets():
    t0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
    at = lambda m: t0 + timedelta(minutes=m)  # noqa: E731
    assert bh.most_in_window([(at(i), "same") for i in range(12)], 60) == 1
    assert bh.most_in_window([(at(i * 5), f"c{i}") for i in range(12)], 60) == 12
    assert bh.most_in_window([(at(i * 20), f"c{i}") for i in range(12)], 60) == 4


# ------------------------------------------------------------------------------- against the real schema (rolled back)
@pytest.fixture
def conn():
    from shared.db import connect
    try:
        c = connect()
    except psycopg.OperationalError:
        pytest.skip("no database")
    with c.transaction(force_rollback=True):
        # Start from the seeded tracker (ENG-4471 only), whatever this database has been used for.
        c.execute("delete from bug_handoffs")
        c.execute("delete from bugs where id <> 'ENG-4471'")
        yield c
    c.close()


def report(conn, tid, status="inconclusive", owner="engineering", evidence=(), code=None, cus="keep", **dec):
    if cus != "keep":
        conn.execute("update tickets set customer_id = %s where id = %s", (cus, tid))
    s, b, c = conn.execute("select subject, body, customer_id from tickets where id=%s", (tid,)).fetchone()
    d = decision(**{"category": "api_bug", "priority": "P3", "risk": "medium", **dec})
    d.entities.error_code = code
    f = Finding(status=status, root_cause="cause" if status == "found" else "", confidence="medium", waiting_on="",
                evidence=[EvidenceItem(id=i, fact="x") for i in evidence], what_is_missing="", next_step_owner=owner,
                injection_suspected=False)
    run = PipelineRun(TicketIn(tid, s, b, "developer", c), route="engineering_handoff")
    run.triage = FakeTriage(d).triage("", "", "")
    run.investigation = InvestigationResult(status=status, root_cause=f.root_cause, finding=f, category="api_bug")
    save(conn, run)
    return bh.handoff(conn, tid)


def counts(conn, bug):
    b = next(x for x in bh.bug_list(conn) if x["id"] == bug)
    return b["customers"], b["tickets"]


def last_draft(conn, tid):
    return conn.execute("select detail from audit_log where ticket_id=%s and step='draft' order by id desc limit 1", (tid,)).fetchone()[0]


def label(conn, tid):
    e = end_labels(conn, datetime(2026, 12, 1, tzinfo=timezone.utc))[tid]
    return e.owner, e.next_step


def test_three_customers_one_bug(conn):
    assert report(conn, "tkt_0013", code=CODE)["match"] == "new"
    report(conn, "tkt_0014", code=CODE)
    report(conn, "tkt_0015")
    assert len(bh.open_bugs(conn)) == 1 and label(conn, "tkt_0013") == ("support", "Approve the drafted bug report.")

    bug, others = bh.log_bug(conn, "tkt_0013", by="human:sam")
    assert others == ["tkt_0014"] and counts(conn, bug) == (2, 2)             # same code: linked by code
    h = bh.handoff(conn, "tkt_0015")                                          # only described: Sam picks
    assert (h["status"], h["match"], h["candidates"]) == ("pending", "unsure", [bug])
    bh.link(conn, "tkt_0015", bug, by="human:sam")
    assert counts(conn, bug) == (3, 3) and label(conn, "tkt_0014")[0] == "engineering"
    assert bug in last_draft(conn, "tkt_0014")["draft"]["body"]

    assert bh.mark_fixed(conn, bug, by="human:dev") == ["tkt_0013", "tkt_0014", "tkt_0015"]
    assert all("now fixed" in last_draft(conn, t)["draft"]["body"] for t in ("tkt_0013", "tkt_0014", "tkt_0015"))
    assert "closing reply" in label(conn, "tkt_0013")[1]


def test_tkt_0009_never_creates_a_bug_and_keeps_its_answer(conn):
    before = last_id = conn.execute("select count(*) from bugs").fetchone()[0]
    h = report(conn, "tkt_0009", "found", "merchant", ("evt_000147", "TS-002§2"))
    assert (h["status"], h["candidates"]) == ("pending", ["ENG-4471"])        # already logged: KI-001 names it
    assert conn.execute("select count(*) from bugs").fetchone()[0] == before == last_id
    d = last_draft(conn, "tkt_0009")
    bh.link(conn, "tkt_0009", "ENG-4471", by="human:sam")
    assert counts(conn, "ENG-4471") == (1, 1) and last_draft(conn, "tkt_0009") == d    # how-to-fix reply not replaced


def test_customer_side_cause_with_no_logged_bug_is_not_ours_until_sam_says_so(conn):
    h = report(conn, "tkt_0009", "found", "merchant", ("evt_000147",))
    assert (h["status"], h["decided_by"]) == ("not_a_bug", bh.SYSTEM) and label(conn, "tkt_0009")[0] == "support"
    bug, _ = bh.log_bug(conn, "tkt_0009", by="human:sam", title="Overruled")
    assert counts(conn, bug) == (1, 1) and bug in last_draft(conn, "tkt_0009")["draft"]["body"]


def test_outage_and_flagged_tickets_get_no_handoff(conn):
    assert report(conn, "tkt_0010", category="outage", priority="P1") is None
    assert report(conn, "tkt_0013", inj=True, risk="high", code=CODE) is None


def test_same_customer_twice_is_one_customer_and_unknown_sender_is_none(conn):
    report(conn, "tkt_0013", code=CODE)
    bug, _ = bh.log_bug(conn, "tkt_0013", by="human:sam")
    report(conn, "tkt_0014", code=CODE, cus="cus_0009")
    assert counts(conn, bug) == (1, 2)
    report(conn, "tkt_0014", code=CODE)                                       # re-run: still counted once
    assert counts(conn, bug) == (1, 2)


def test_undo_a_wrong_match(conn):
    report(conn, "tkt_0013", code=CODE)
    bug, _ = bh.log_bug(conn, "tkt_0013", by="human:sam")
    assert report(conn, "tkt_0014", code=CODE)["bug_id"] == bug
    bh.unlink(conn, "tkt_0014", by="human:sam")
    h = bh.handoff(conn, "tkt_0014")
    assert h["status"] == "pending" and h["not_bugs"] == [bug] and counts(conn, bug) == (1, 1)
    assert last_draft(conn, "tkt_0014")["draft"] is None                      # the wrong bug number is gone
    assert report(conn, "tkt_0014", code=CODE)["status"] == "pending"         # a re-run does not link it back


def test_a_bug_cannot_be_logged_twice(conn):
    report(conn, "tkt_0013", code=CODE)
    bh.log_bug(conn, "tkt_0013", by="human:sam")
    with pytest.raises(bh.HandoffError, match="already linked"):
        bh.log_bug(conn, "tkt_0013", by="human:sam")


@pytest.mark.parametrize("sql", [
    "insert into bugs (title, area, summary, created_by) values ('x','sdk','x','agent:investigation')",
    "insert into bugs (title, area, summary, created_by) values ('x','sdk','x','human:')",
    "update bug_handoffs set status='linked', bug_id='ENG-4471', decided_by='system:bug_match', decided_at=now() where ticket_id='tkt_0013'"])
def test_database_refuses_a_bug_or_an_unclear_link_without_a_person(conn, sql):
    report(conn, "tkt_0013", code=CODE)
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
        conn.execute(sql)


def test_only_a_named_person_decides(conn):
    report(conn, "tkt_0013", code=CODE)
    for by in ("agent:x", "system:bug_match", "human:", "human: "):
        with pytest.raises(bh.HandoffError):
            bh.log_bug(conn, "tkt_0013", by=by)


def test_spike_alerts_on_call_once_before_anyone_approves(conn, monkeypatch):
    monkeypatch.setattr(bh, "model_config", lambda _: {"update_within_business_days": 2,
                                                       "spike": {"customers": 3, "within_minutes": 60}})
    for tid in ("tkt_0013", "tkt_0014", "tkt_0015"):
        report(conn, tid, code=None)
        conn.execute("update tickets set body = body || ' error 500' where id=%s", (tid,))
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert not [s for s in bh.spikes(conn, now) if s["customers"] == 3]
    for tid in ("tkt_0013", "tkt_0014", "tkt_0015", "tkt_0015"):
        report(conn, tid)
    got = [s for s in bh.spikes(conn, now) if s["customers"] == 3]
    assert len(got) == 1 and got[0]["owner"] == "on_call" and got[0]["key"] == "credit_notes 500"


def test_update_promise_moves_only_when_sam_says_it_was_sent(conn):
    report(conn, "tkt_0013", code=CODE)
    bug, _ = bh.log_bug(conn, "tkt_0013", by="human:sam")
    conn.execute("update bug_handoffs set update_by = '2026-12-01' where bug_id=%s", (bug,))
    due = bh.update_sent(conn, bug, by="human:sam")
    assert due > date(2026, 12, 1) and bh.handoff(conn, "tkt_0013")["update_by"] == due
    with pytest.raises(bh.HandoffError):
        bh.update_sent(conn, "ENG-4471", by="human:sam")                      # nobody was promised anything


def test_signature_round_trips_through_the_database():
    s = sig()
    assert Signature(**s.as_dict()) == s
