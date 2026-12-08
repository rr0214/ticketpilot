"""Retrieval metrics for the knowledge agent. Pure functions over ranked citation-key lists, so they are unit tested.

Definitions (expected = a row's kb_primary_citations, the sections a correct answer must cite):
    recall@k   share of expected keys found in the top k, averaged over rows. "Did drafting get what it needs?"
    hit@k      share of rows with at least one expected key in the top k.
    MRR        mean of 1 / rank of the first expected key (0 if none). "How high is the first right answer?"
    precision  share of delivered chunks that are expected keys (final output only; low precision = more tokens
               and more distraction for drafting, not a wrong answer, because supporting sections are legitimate).
"""
from __future__ import annotations

import math
from statistics import mean
from typing import Iterable, Optional

SUPERSEDED_DOCS = ("POL-002",)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def ratio(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"score": (k / n) if n else None, "k": k, "n": n, "ci95": [round(lo, 3), round(hi, 3)]}


def recall_at(ranked: list[str], expected: Iterable[str], k: int) -> float:
    exp = set(expected)
    return len(exp & set(ranked[:k])) / len(exp) if exp else 0.0


def hit_at(ranked: list[str], expected: Iterable[str], k: int) -> bool:
    return bool(set(expected) & set(ranked[:k]))


def reciprocal_rank(ranked: list[str], expected: Iterable[str]) -> float:
    exp = set(expected)
    for i, key in enumerate(ranked, 1):
        if key in exp:
            return 1.0 / i
    return 0.0


def leaks_superseded(ranked: list[str], k: int) -> bool:
    return any(key.split("§")[0] in SUPERSEDED_DOCS for key in ranked[:k])


def ranking_summary(rankings: dict[str, list[str]], rows: list[dict], k: int) -> dict:
    """rankings: row id -> ranked citation keys. Scored on answerable rows that have expected citations."""
    scored = [r for r in rows if r["answerable_from_kb"] and r["kb_primary_citations"]]
    if not scored:
        return {"n": 0}
    rec = [recall_at(rankings[r["id"]], r["kb_primary_citations"], k) for r in scored]
    hits = sum(hit_at(rankings[r["id"]], r["kb_primary_citations"], k) for r in scored)
    rr = [reciprocal_rank(rankings[r["id"]], r["kb_primary_citations"]) for r in scored]
    return {"n": len(scored), f"recall@{k}": round(mean(rec), 3), f"hit@{k}": ratio(hits, len(scored)),
            "mrr": round(mean(rr), 3), "full_recall_rows": sum(1 for x in rec if x == 1.0)}


def percentile(xs: list[float], p: float) -> Optional[float]:
    if not xs:
        return None
    xs = sorted(xs)
    i = (len(xs) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)
