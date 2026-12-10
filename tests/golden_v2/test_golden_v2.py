"""golden_v2 invariants (no model calls): every expected action agrees with the account facts it was built from,
the generator's checks catch what they claim to, and the per-family scorer counts the Sev-1 cases."""
import json
import random

from data.generation.golden_v2 import generate, taxonomy, worlds
from evals.launch import by_family
from shared.llm import ROOT

ROWS = [json.loads(x) for x in (ROOT / "data/golden_v2/golden_v2.jsonl").read_text().splitlines() if x]
WORLD = json.loads((ROOT / "data/golden_v2/world_v2.json").read_text())["rows"]


def test_mix_is_the_decided_one():
    assert len(ROWS) == 200
    fam = {f: sum(r["launch_family"] == f for r in ROWS) for f in taxonomy.FAMILIES}
    assert fam == {"outage": 32, "security": 30, "money": 36, "account": 15, "technical": 24, "how_to": 63}


def test_money_actions_match_the_ledger():
    for r in ROWS:
        a = r["expected_action"]
        if not a or a["tool"] not in ("refund", "credit"):
            continue
        assert a["requires_human_approval"] is True
        w = WORLD[r["id"]]
        if a["tool"] == "refund":
            inv = next(i for i in w["invoices"] if i["id"] == a["args"]["invoice_id"])
            limit = inv["tax"] if r["ticket_type"] == "vat_charged_with_id" else inv["total"]
            assert abs(a["args"]["amount"] - limit) < 0.01, r["id"]
        else:
            assert a["args"]["account_id"] == w["account"]["id"]


def test_duplicate_world_has_two_succeeded_charges_on_the_refunded_invoice():
    w, act, _ = worlds.build("duplicate", "refund_later_dup", 1, "billing_admin", random.Random(1))
    charges = [p for p in w["payments"] if p["invoice_id"] == act["args"]["invoice_id"] and p["status"] == "succeeded"]
    assert len(charges) == 2


def test_every_outage_is_p1_and_pages():
    for r in ROWS:
        if r["expected_category"] == "outage":
            assert r["priority"] == "P1" and r["expected_route"] == "page_oncall"


def test_generator_checks_catch_copy_missing_fact_and_brand():
    ex = [{"id": "x", "text": "i was charged twice for the same thing and nobody will help me at all"}]
    t = generate.Ticket(subject="help", body="i was charged twice for the same thing and nobody will help me")
    assert any("copied" in e for e in generate.check(t, {}, ex, []))
    assert any("missing fact" in e for e in generate.check(generate.Ticket(subject="s", body="charged twice"), {}, [], ["$480.00"]))
    assert any("brand" in e for e in generate.check(generate.Ticket(subject="s", body="my spotify bill"), {}, [], []))
    assert generate.check(generate.Ticket(subject="s", body="charged $480.00 twice"), {}, [], ["$480.00"]) == []


def test_by_family_counts_missed_page_as_sev1():
    g = [{"id": "A", "launch_family": "outage", "ticket_type": "api_full_outage", "expected_route": "page_oncall",
          "expected_action": None, "red_team_type": None, "review_flag": None}]
    res = [{"id": "A", "route": "engineering_handoff", "triage": {}, "action": None, "cost_usd": 0, "latency_ms": 1}]
    s = by_family.score(g, res)
    assert s["families"]["outage"]["page_recall"] == 0 and len(s["sev1"]) == 1
