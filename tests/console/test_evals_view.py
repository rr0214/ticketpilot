"""The Evals tab reads only committed result files. If a run is renamed or removed, fail here, not on the hosted demo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "console"))
import evals_view as ev  # noqa: E402


def test_scorecard_rows_load_from_committed_runs():
    rows = ev.scorecard()
    assert [r["agent"] for r in rows] == ["Triage", "Knowledge (RAG)", "Action", "Drafting", "Investigation", "Whole system"]
    for r in rows:
        assert r["score"] and r["cost"] > 0 and r["p95"] > 0 and isinstance(r["pass"], bool)


def test_triage_row_follows_latest_prompt_version():
    assert ev.scorecard()[0]["version"] == ev.VERSIONS[-1]["version"]


def test_every_story_has_before_after_numbers_and_ticket_ids():
    for s in ev.STORIES:
        assert s["tickets"] and all(s[k] for k in ("wrong", "found", "changed"))
        rows = ev.story_metrics(s)
        assert rows and all(len(r) == 4 for r in rows)
