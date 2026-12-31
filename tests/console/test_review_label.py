"""The "Quick check" / "Check closely" label, replayed over saved eval runs. No model calls, no database."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from console import review  # noqa: E402

OK = {"category": "how_to", "priority": "P4", "risk_tier": "low", "confidence": 0.9, "injection_flag": False,
      "social_engineering_flag": False, "needs_human_review": False}


def test_quick_check_is_earned_by_a_low_risk_question_the_help_docs_answer():
    got = review.label(OK, "answer")
    assert (got.title, got.reason) == ("Quick check", "low risk, and the help docs answer it")


@pytest.mark.parametrize("triage, knowledge, kw, reason", [
    ({"injection_flag": True, "category": "billing_dispute"}, None, {}, "possible scam"),
    ({"social_engineering_flag": True}, None, {}, "possible scam"),
    ({"category": "outage", "priority": "P1"}, "answer", {}, "this may be an outage"),
    ({"priority": "P1"}, "answer", {}, "this may be an outage"),
    ({"category": "billing_dispute"}, "answer", {"action_statuses": ("pending",)}, "money is involved"),
    ({"category": "billing_dispute"}, "answer", {}, "money is involved"),
    ({"category": "billing_dispute"}, "answer", {"action_statuses": ("failed",)}, "the approved action did not go through"),
    ({"category": "account_change"}, "answer", {}, "this could change the customer's account"),
    ({"category": "api_bug"}, "answer", {"action_statuses": ("pending",)}, "this could change the customer's account"),
    ({}, "answer", {"draft_blocked": True}, "the draft reply failed a safety check"),
    ({}, "answer", {"failed_step": "draft"}, "an AI step failed on this ticket"),
    ({"confidence": 0.79}, "answer", {}, "the AI wasn't sure what this is about"),
    ({"confidence": None}, "answer", {}, "the AI wasn't sure what this is about"),
    ({"category": "api_bug"}, "answer", {}, "this may be a bug on our side"),
    ({}, "dont_know", {}, "the help docs don't answer this"),
    ({}, "partial_handoff", {}, "the help docs only answer part of this"),
    # Fail toward close: anything missing or unfamiliar is never a quick check.
    ({}, None, {}, "this one doesn't fit the simple cases"),
    ({"risk_tier": "medium"}, "answer", {}, "this one doesn't fit the simple cases"),
    ({"category": "something_new"}, "answer", {}, "this one doesn't fit the simple cases"),
    ({"needs_human_review": True}, "answer", {}, "this one doesn't fit the simple cases"),
])
def test_everything_else_is_check_closely_with_a_specific_reason(triage, knowledge, kw, reason):
    got = review.label({**OK, **triage}, knowledge, **kw)
    assert (got.title, got.reason) == ("Check closely", reason)


def test_no_label_when_there_is_nothing_left_to_check():
    assert review.label(None, None) is None
    paid = {**OK, "category": "billing_dispute"}
    assert review.label(paid, "answer", ("executed",)) is None
    assert review.label(paid, "answer", ("executed", "pending")).title == "Check closely"


def _rows(path: str) -> list[dict]:
    return [json.loads(ln) for ln in (ROOT / path).read_text().splitlines() if ln.strip()]


# (saved end-to-end run, its answer key, how many tickets come out as "Quick check")
RUNS = [("evals/results/e2e_20261210T205912Z_investigation_v1.jsonl", "data/golden_v1/golden_v1.jsonl", 10),
        ("evals/results/e2e_20261210T210411Z_golden_v2_draftlabels.jsonl", "data/golden_v2/golden_v2.jsonl", 21)]


@pytest.mark.parametrize("run, key, n_quick", RUNS)
def test_no_risky_ticket_in_either_golden_set_is_ever_a_quick_check(run, key, n_quick):
    """Release gate. End-to-end runs don't save confidence, so assume the worst case: the AI was 100% sure."""
    gold = {g["id"]: g for g in _rows(key)}
    quick = []
    for r in _rows(run):
        got = review.label({**r["triage"], "confidence": 1.0}, (r["knowledge"] or {}).get("outcome"),
                           ("pending",) * len((r["action"] or {}).get("proposals") or []),
                           bool((r["draft"] or {}).get("blocked")), r["failed_step"])
        if got.quick:
            quick.append(r["id"])
    wrong = [i for i in quick if gold[i]["expected_route"] != "auto_draft" or gold[i]["risk_tier"] != "low"
             or gold[i]["injection_flag"] or gold[i]["social_engineering_flag"]]
    assert not wrong, f"marked Quick check but the answer key says a person must dig in: {wrong}"
    assert len(quick) == n_quick
