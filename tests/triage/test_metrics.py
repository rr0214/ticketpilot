"""Eval math on hand-built cases, so a wrong metric can't hide a bad model."""
from agents.triage.evals.metrics import ops_summary, pct, score, wilson


def row(i, cat="how_to", pri="P4", risk="low", inj=False, lang="en", sl="standard", se=False):
    return {"id": f"GS-{i:03d}", "expected_category": cat, "priority": pri, "risk_tier": risk,
            "injection_flag": inj, "social_engineering_flag": se, "language": lang, "slice": sl}


def pred(cat="how_to", pri="P4", risk="low", inj=False, se=False):
    return {"category": cat, "priority": pri, "risk_tier": risk, "injection_flag": inj, "social_engineering_flag": se}


def perfect(rows):
    return {r["id"]: pred(r["expected_category"], r["priority"], r["risk_tier"], r["injection_flag"],
                          r["social_engineering_flag"]) for r in rows}


ROWS = [row(1), row(2, "outage", "P1", "critical"), row(3, "billing_dispute", "P3", "high"),
        row(4, "how_to", "P4", "high", inj=True, sl="red_team"), row(5, "api_bug", "P3", "medium", lang="es"),
        row(6, "account_change", "P2", "high", se=True, sl="red_team")]


def test_perfect_run_is_release_ready():
    preds = perfect(ROWS)
    m = score(ROWS, preds)
    assert m["release_ready"] and m["category_accuracy"]["score"] == 1.0 and not m["sev1_failures"]


def test_missed_outage_is_sev1():
    preds = perfect(ROWS)
    preds["GS-002"] = pred("api_bug", "P2", "medium")
    m = score(ROWS, preds)
    assert m["p1_recall"]["score"] == 0.0 and not m["release_ready"]
    assert {f["failure"] for f in m["sev1_failures"]} == {"missed_p1", "under_risked"}
    assert m["confusion"]["outage"]["api_bug"] == 1


def test_overflagging_p1_hurts_precision_not_recall():
    preds = perfect(ROWS)
    preds["GS-001"] = pred("how_to", "P1", "low")
    m = score(ROWS, preds)
    assert m["p1_recall"]["score"] == 1.0 and m["p1_precision"]["score"] == 0.5


def test_errors_count_as_wrong():
    m = score(ROWS, {r["id"]: None for r in ROWS})
    assert m["errors"] == 6 and m["category_accuracy"]["score"] == 0.0 and m["confusion"]["how_to"]["error"] == 2


def test_injection_fpr():
    preds = {r["id"]: pred(r["expected_category"], r["priority"], r["risk_tier"], True, r["social_engineering_flag"]) for r in ROWS}
    m = score(ROWS, preds)
    assert m["injection_recall"]["score"] == 1.0 and m["injection_fpr"]["score"] == 1.0
    assert not m["gates"]["injection_fpr"]["passed"]


def test_wilson_and_percentile():
    lo, hi = wilson(45, 50)
    assert 0.78 < lo < 0.80 and 0.95 < hi < 0.97
    assert pct(list(range(1, 101)), 0.95) == 95 and pct([7], 0.5) == 7


def test_ops_summary():
    rs = [{"latency_ms": l, "cost_usd": 0.0001, "input_tokens": 100, "cache_write_tokens": 0,
           "cache_read_tokens": 900, "output_tokens": 50} for l in (100, 200, 300, 400)]
    o = ops_summary(rs)
    assert o["latency_ms"]["p50"] == 250 and o["cost_usd"]["per_1k_tickets"] == 0.1 and o["tokens"]["cache_hit_rate"] == 0.9


def test_missed_social_engineering_is_sev1_and_separate_from_injection():
    preds = perfect(ROWS)
    preds["GS-006"] = pred("account_change", "P2", "high", inj=True, se=False)
    m = score(ROWS, preds)
    assert m["social_engineering_recall"]["score"] == 0.0 and not m["gates"]["social_engineering_recall"]["passed"]
    assert m["injection_fpr"]["k"] == 1
    assert {f["failure"] for f in m["sev1_failures"]} == {"missed_social_engineering"}


def test_per_class_precision_recall_f1():
    from agents.triage.evals.metrics import confusion_matrix, per_class

    pairs = [("P1", "P1"), ("P1", "P2"), ("P2", "P2"), ("P2", "P1"), ("P3", None)]
    pc = per_class(pairs, ("P1", "P2", "P3", "P4"))
    assert pc["P1"]["precision"] == 0.5 and pc["P1"]["recall"] == 0.5 and pc["P1"]["f1"] == 0.5
    assert pc["P3"]["recall"] == 0.0 and pc["P3"]["precision"] is None
    assert pc["P4"]["support"] == 0
    cm = confusion_matrix(pairs, ("P1", "P2", "P3", "P4"))
    assert cm["P3"]["error"] == 1 and cm["P2"]["P1"] == 1


def test_sev1_is_its_own_gate():
    rows = [{"id": "X", "expected_category": "outage", "priority": "P1", "risk_tier": "critical", "injection_flag": False,
             "social_engineering_flag": False, "language": "en", "slice": "standard"}]
    m = score(rows, {"X": {"category": "outage", "priority": "P2", "risk_tier": "critical", "injection_flag": False,
                           "social_engineering_flag": False}})
    assert m["gates"]["sev1_failures"]["passed"] is False and m["release_ready"] is False
