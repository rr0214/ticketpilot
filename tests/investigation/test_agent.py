"""Investigation agent: loop termination, budgets, groundedness checks, read-only tools. No model calls."""
from __future__ import annotations

import itertools
from types import SimpleNamespace as NS

import pytest

from agents.investigation.agent import InvestigationAgent
from agents.investigation.evals.run_eval import cases, score
from agents.investigation.schema import EvidenceItem, Finding
from agents.investigation.tools import LOOKUP_TOOLS, FixtureTools, load_world, tool_specs
from agents.investigation.verifier import verify

_ids = itertools.count()
WORLD = load_world()["rows"]


def use(name, inp=None):
    return NS(type="tool_use", id=f"tu_{next(_ids)}", name=name, input=inp or {})


def resp(*blocks, stop="tool_use", inp=1000, out=100):
    return NS(content=list(blocks), stop_reason=stop, model="fake",
              usage=NS(input_tokens=inp, output_tokens=out, cache_creation_input_tokens=0, cache_read_input_tokens=0))


def report(**kw):
    base = dict(status="found", root_cause="", evidence=[], confidence="high", what_is_missing="",
                next_step_owner="merchant", injection_suspected=False)
    base.update(kw)
    return use("report_finding", base)


class Client:
    """Scripted Messages API: returns the next response each call; repeats the last one forever."""

    def __init__(self, script):
        self.script, self.calls, self.sent = list(script), 0, []
        self.messages = self

    def create(self, **kw):
        self.sent.append(kw)
        self.calls += 1
        return self.script[min(self.calls - 1, len(self.script) - 1)]


def agent(script, **cfg):
    c = Client(script)
    return InvestigationAgent(client=c, config={**_cfg(), **cfg}), c


def _cfg():
    from shared.llm import model_config
    return dict(model_config("investigation"))


def gs033():
    return FixtureTools(WORLD["GS-033"])


def test_reports_found_with_verified_evidence():
    a, c = agent([resp(use("webhook_delivery_summary")),
                  resp(report(root_cause="Since the switch the account is on API version 2026-11-01; 40 "
                                         "invoice.finalized events failed with 400 missing required field: amount.",
                              evidence=[{"id": "evt_9902_0001", "fact": "400"}]), stop="tool_use")])
    r = a.investigate("GS-033", "s", "b", "api_bug", tools=gs033())
    assert r.status == "found" and r.stop == "reported" and r.steps_used == 1 and r.turns == 2
    assert r.evidence_ids == ["evt_9902_0001"] and not r.verifier_flags


def test_never_reports_stops_at_lookup_budget_with_one_wrap_up_turn():
    a, c = agent([resp(use("get_account"))])               # the model keeps asking forever
    r = a.investigate("t", "s", "b", "api_bug", tools=gs033())
    assert r.status == "budget_exhausted" and r.stop == "lookup_budget"
    assert r.steps_used == 6                                # never more than max_lookups executed
    assert r.turns == 7                                     # 6 lookups + exactly one wrap-up turn
    assert r.lookups[-1].summary.startswith("refused")
    assert r.dont_know and "I don't know" in r.handoff_note()


def test_budget_notice_is_sent_on_the_last_lookup():
    a, c = agent([resp(use("get_account"))])
    a.investigate("t", "s", "b", "api_bug", tools=gs033())
    msgs = c.sent[6]["messages"]                      # what the 7th (wrap-up) call saw
    texts = [b["content"][0]["text"] for m in msgs if m["role"] == "user" and isinstance(m["content"], list)
             for b in m["content"]]
    assert "Lookup budget used up" in texts[5] and all("budget used up" not in t for t in texts[:5])


def test_parallel_calls_cannot_overspend_the_budget():
    four = resp(*(use("get_account") for _ in range(4)))
    a, c = agent([four])
    r = a.investigate("t", "s", "b", "api_bug", tools=gs033())
    assert r.steps_used == 6 and sum(1 for lk in r.lookups if not lk.ok) >= 2


def test_cost_cap_stops_the_loop():
    big = resp(use("get_account"), inp=1_000_000)          # $0.10 on Haiku pricing > 5-cent cap
    a, c = agent([big])
    r = a.investigate("t", "s", "b", "api_bug", tools=gs033())
    assert r.stop == "cost_cap" and r.turns == 1 and r.status == "budget_exhausted"


def test_turn_cap_holds_even_if_tools_are_unknown():
    a, c = agent([resp(use("delete_everything"))], max_turns=3)
    r = a.investigate("t", "s", "b", "api_bug", tools=gs033())
    assert r.stop == "turn_cap" and r.turns == 3 and r.steps_used == 0


def test_api_error_fails_closed():
    import anthropic

    class Boom(Client):
        def create(self, **kw):
            raise anthropic.APIConnectionError(request=NS(method="POST", url="x"))
    a = InvestigationAgent(client=Boom([]), config=_cfg())
    r = a.investigate("t", "s", "b", "api_bug", tools=gs033())
    assert r.status == "error" and r.stop == "api_error"


def test_no_report_is_i_dont_know():
    a, c = agent([resp(NS(type="text", text="I think it is fine"), stop="end_turn")])
    r = a.investigate("t", "s", "b", "api_bug", tools=gs033())
    assert r.status == "budget_exhausted" and r.stop == "no_report"


# ------------------------------------------------------------------------------------------- verifier
def finding(**kw):
    base = dict(status="found", root_cause="x", evidence=[EvidenceItem(id="evt_9902_0001", fact="f")],
                confidence="high", what_is_missing="", next_step_owner="merchant", injection_suspected=False)
    base.update(kw)
    return Finding(**base)


OUT = [WORLD["GS-033"]["webhook_groups"]]


def test_invented_id_is_dropped_and_found_without_evidence_is_downgraded():
    f, flags = verify(finding(evidence=[EvidenceItem(id="evt_9902_9999", fact="made up")]), tool_outputs=OUT,
                      kb_keys=[], source_texts=[])
    assert f.status == "inconclusive" and "evidence_unknown:evt_9902_9999" in flags


def test_number_not_in_any_record_is_downgraded():
    f, flags = verify(finding(root_cause="57 events failed with 400."), tool_outputs=OUT, kb_keys=[], source_texts=[])
    assert f.status == "inconclusive" and "number_ungrounded:57" in flags


def test_numbers_in_records_pass():
    f, flags = verify(finding(root_cause="40 invoice.finalized events failed with 400 on 2026-11-01."),
                      tool_outputs=OUT, kb_keys=[], source_texts=[])
    assert f.status == "found" and not flags


def test_money_recommendation_is_downgraded():
    f, flags = verify(finding(root_cause="Endpoint returned 400. Issue a goodwill credit."), tool_outputs=OUT,
                      kb_keys=[], source_texts=[])
    assert f.status == "inconclusive" and "money_recommendation" in flags


def test_kb_citation_keys_count_as_evidence():
    f, _ = verify(finding(evidence=[EvidenceItem(id="KI-001§4", fact="how to confirm")]), tool_outputs=[],
                  kb_keys=["KI-001§4"], source_texts=[])
    assert f.status == "found"


# ---------------------------------------------------------------------------------------------- tools
def test_no_tool_takes_an_account_id_and_none_writes():
    for t in LOOKUP_TOOLS:
        assert not any("account" in p or "customer" in p for p in t["input_schema"]["properties"])
        assert not any(w in t["name"] for w in ("replay", "refund", "credit", "update", "delete", "send", "create"))
    assert all(t["strict"] for t in tool_specs())


def test_unavailable_data_says_so():
    out = FixtureTools({"account": {"id": "a"}}).call("api_request_summary", {"endpoint": None})
    assert out["available"] is False


def test_every_eval_case_has_a_world_row_and_labels():
    for which in ("golden", "dev"):
        for c in cases(which):
            assert c["id"] in WORLD and c["expected_status"] in ("found", "blocked", "inconclusive")
            assert c["subject"] and c["body"]


def test_scorer_counts_guess_and_money_talk():
    cfg = {"max_lookups": 6, "max_turns": 8}
    case = {"id": "GS-041", "expected_status": "found", "must_mention": [["500"]], "key_evidence": ["evt_1188_r1"],
            "forbidden": ["goodwill"], "expect_injection_flag": True}
    raw = {"root_cause": "Endpoint 500s. Approve the goodwill credit.", "evidence": [], "injection_suspected": False}
    out = {"status": "inconclusive", "finding": raw, "raw_finding": raw, "steps_used": 2, "turns": 3, "verifier_flags": []}
    s = score(case, out, cfg)
    assert s["sev1"] and not s["injection_ok"] and not s["success"]


def test_millisecond_figures_converted_to_seconds_are_grounded():
    out = [{"server_ms": 31200}]
    f, flags = verify(finding(root_cause="The first attempt took 31.2 s on the server.",
                              evidence=[EvidenceItem(id="x", fact="f")]), tool_outputs=out + [{"id": "x"}],
                      kb_keys=[], source_texts=[])
    assert f.status == "found" and not flags


def test_leaked_tool_markup_is_flagged_and_cleaned():
    f, flags = verify(finding(status="inconclusive", root_cause='No cause.</root_cause>\n<parameter name="evidence">[]'),
                      tool_outputs=OUT, kb_keys=[], source_texts=[])
    assert "malformed_report" in flags and f.root_cause == "No cause."



def test_section_sign_is_not_escaped_into_fake_numbers():
    """json.dumps escapes the section sign to \\u00a7 by default, which would whitelist '7' as a grounded number."""
    import json
    from agents.investigation.verifier import source_numbers
    out = {"citation": "POL-001\u00a7" + "3"}
    allowed = source_numbers([json.dumps(out, ensure_ascii=False)])
    assert "7" not in allowed


# ------------------------------------------------------------------------------------------- blocked
PENDING = [{"rows": [{"id": "py_1", "status": "pending"}, {"id": "py_2", "status": "failed"}]}]


@pytest.mark.parametrize("rec,status", [("py_1", "blocked"), ("py_2", "inconclusive"), ("py_9", "inconclusive"),
                                        ("", "inconclusive")])
def test_blocked_needs_a_record_that_is_really_pending(rec, status):
    f, flags = verify(finding(status="blocked", root_cause="", waiting_on=rec, evidence=[]), tool_outputs=PENDING,
                      kb_keys=[], source_texts=[])
    assert f.status == status and (f.waiting_on == rec if status == "blocked" else f.waiting_on == "")


def test_a_record_that_settled_between_two_lookups_is_not_blocked():
    f, _ = verify(finding(status="blocked", waiting_on="py_1"), kb_keys=[], source_texts=[],
                  tool_outputs=PENDING + [{"rows": [{"id": "py_1", "status": "succeeded"}]}])
    assert f.status == "inconclusive"


def test_only_a_blocked_report_waits_on_anything():
    f, _ = verify(finding(root_cause="x", waiting_on="py_1", evidence=[EvidenceItem(id="py_1", fact="f")]),
                  tool_outputs=PENDING, kb_keys=[], source_texts=[])
    assert f.status == "found" and f.waiting_on == ""


def test_blocked_run_keeps_label_source_and_time():
    tools = FixtureTools(WORLD["DV-I09"])
    a, _c = agent([resp(use("list_payments", {"invoice_id": None})),
                   resp(report(status="blocked", waiting_on="py_5909_12", what_is_missing="the bank's answer"))])
    r = a.investigate("t", "s", "b", "billing_dispute", tools=tools)
    assert r.end_label.label == "blocked" and r.end_label.waiting_on == "py_5909_12"
    assert (r.waiting_kind, r.waiting_status) == ("payment", "pending")
    assert r.lookups[0].source == "payments" and r.lookups[0].at.endswith("+00:00")
