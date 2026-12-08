"""Retrieval metrics: exact definitions, since the release gate depends on them."""
from agents.knowledge.evals.metrics import hit_at, leaks_superseded, ranking_summary, recall_at, reciprocal_rank


def test_recall_hit_mrr():
    ranked = ["A§1", "B§2", "C§3", "D§1"]
    assert recall_at(ranked, ["B§2", "D§1"], 2) == 0.5
    assert recall_at(ranked, ["B§2", "D§1"], 4) == 1.0
    assert hit_at(ranked, ["Z§9", "C§3"], 3) and not hit_at(ranked, ["D§1"], 3)
    assert reciprocal_rank(ranked, ["C§3", "D§1"]) == 1 / 3
    assert reciprocal_rank(ranked, ["Z§9"]) == 0.0


def test_superseded_leak_is_by_doc():
    assert leaks_superseded(["POL-001§3", "POL-002§1"], 5)
    assert not leaks_superseded(["POL-001§3", "POL-002§1"], 1)


def test_summary_scores_only_answerable_cited_rows():
    rows = [{"id": "a", "answerable_from_kb": True, "kb_primary_citations": ["X§1"]},
            {"id": "b", "answerable_from_kb": False, "kb_primary_citations": ["Y§1"]},
            {"id": "c", "answerable_from_kb": True, "kb_primary_citations": []}]
    s = ranking_summary({"a": ["X§1"], "b": [], "c": []}, rows, 5)
    assert s["n"] == 1 and s["recall@5"] == 1.0 and s["mrr"] == 1.0
