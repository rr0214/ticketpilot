"""The Evals tab reads only committed result files. If a run is renamed or removed, fail here, not on the hosted demo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "console"))
import evals_view as ev  # noqa: E402


def test_scorecard_rows_load_from_committed_runs():
    rows = ev.scorecard()
    assert [r["agent"] for r in rows] == ["Triage", "Knowledge (RAG)", "Action", "Drafting", "Investigation", "Whole system",
                                          "Whole system, harder test"]
    for r in rows:
        assert r["score"] and r["cost"] > 0 and r["p95"] > 0 and isinstance(r["pass"], bool)


def test_triage_row_follows_latest_prompt_version():
    assert ev.scorecard()[0]["version"] == ev.VERSIONS[-1]["version"]


def test_every_story_has_before_after_numbers_and_ticket_ids():
    for s in ev.STORIES:
        assert s["tickets"] and all(s[k] for k in ("wrong", "found", "changed"))
        rows = ev.story_metrics(s)
        assert rows and all(len(r) == 4 for r in rows)


def test_failures_are_shown_not_hidden():
    rows = {r["agent"]: r for r in ev.scorecard()}
    hard = rows["Whole system, harder test"]
    assert not hard["pass"] and "156/200 (78%)" in hard["score"]
    assert "4 outages not paged, 2 scam tickets not flagged" in hard["score"]
    # one of three identical runs passed: the row must show all three and not claim a pass
    inv = rows["Investigation"]
    assert not inv["pass"] and "10, 6, 8 of 12 in 3 runs" in inv["score"]
