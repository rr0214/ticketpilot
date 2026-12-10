"""SxS eval mechanics: statistics, pairing, position-bias handling, human agreement. No model calls."""
from pathlib import Path

import pytest

from evals.sxs.compare import compare
from evals.sxs.human_picks import agreement
from evals.sxs.pairwise_judge import combine
from evals.sxs.stats import min_discordant_to_detect, min_wins_to_detect, paired_outcomes, sign_test_p

RESULTS = Path(__file__).resolve().parents[2] / "evals" / "results"


def test_sign_test_exact_values():
    assert sign_test_p(0, 0) == 1.0
    assert sign_test_p(2, 1) == 1.0                  # triage_v4 vs v3 end to end: 2 wins, 1 loss
    assert sign_test_p(5, 0) == pytest.approx(0.0625)
    assert sign_test_p(6, 0) == pytest.approx(0.03125)
    assert sign_test_p(3, 3) == 1.0


def test_detectability():
    assert min_discordant_to_detect() == 6          # fewer than 6 disagreements can never be significant
    assert min_wins_to_detect(3) is None
    assert min_wins_to_detect(9) == 8


def test_paired_outcomes_ignores_agreement_and_unscored():
    a = {"t1": True, "t2": False, "t3": True, "t4": False, "t5": None}
    b = {"t1": True, "t2": True, "t3": False, "t4": False, "t5": True, "only_b": True}
    p = paired_outcomes(a, b)
    assert p["b_wins"] == ["t2"] and p["a_wins"] == ["t3"]
    assert p["both_pass"] == ["t1"] and p["both_fail"] == ["t4"] and p["unscored"] == ["t5"]
    assert p["n"] == 4 and p["a_pass"] == 2 and p["b_pass"] == 2 and p["discordant"] == 2


def test_position_bias_becomes_tie():
    # A shown first wins, then B shown first wins: the judge picked "reply 1" both times.
    assert combine({"winner": "1"}, {"winner": "1"}) == ("tie", True)
    assert combine({"winner": "1"}, {"winner": "2"}) == ("A", False)   # A both times
    assert combine({"winner": "2"}, {"winner": "1"}) == ("B", False)   # B both times
    assert combine({"winner": "1"}, {"winner": "tie"}) == ("tie", False)
    assert combine({"winner": None}, {"winner": "1"}) == ("error", False)


def test_agreement_counts_opposites():
    human = {"x": "A", "y": "tie", "z": "B"}
    judge = {"x": "A", "y": "B", "z": "A"}
    a = agreement(human, judge)
    assert a["agree"] == 1 and a["decisive_n"] == 2 and a["decisive_agree"] == 1 and a["opposite"] == ["z"]


@pytest.mark.skipif(not (RESULTS / "e2e_20261209T173430Z_triage_v4.jsonl").exists(), reason="saved runs not present")
def test_triage_v3_vs_v4_end_to_end_is_noise():
    res = compare(RESULTS / "e2e_20261209T172249Z_kb5_realdraft.jsonl", RESULTS / "e2e_20261209T173430Z_triage_v4.jsonl")
    p = res["paired"]
    assert (p["a_pass"], p["b_pass"]) == (47, 48)
    assert p["b_wins"] == ["GS-023", "GS-050"] and p["a_wins"] == ["GS-047"]
    assert p["p_value"] == 1.0
