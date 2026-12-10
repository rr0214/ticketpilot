"""Paired statistics for SxS evals. Pure functions, no model calls, unit-tested in tests/sxs.

Why paired: both variants see the same tickets, so the only tickets that carry evidence are the ones where
they DISAGREE (one passes, the other fails). Tickets both pass or both fail say nothing about which is better.
That is McNemar's test; with few disagreements the exact version is a sign test on the discordant pairs.
"""
from __future__ import annotations

from math import comb
from typing import Optional


def sign_test_p(wins: int, losses: int) -> float:
    """Exact two-sided sign test (= exact McNemar on discordant pairs). Ties are excluded before calling."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def min_wins_to_detect(discordant: int, alpha: float = 0.05) -> Optional[int]:
    """Smallest number of wins out of `discordant` disagreements that would reach p < alpha. None if impossible."""
    for w in range((discordant + 1) // 2, discordant + 1):
        if sign_test_p(w, discordant - w) < alpha:
            return w
    return None


def min_discordant_to_detect(alpha: float = 0.05) -> int:
    """Fewest disagreements that can ever be significant (every one a win): 6 at alpha 0.05."""
    d = 1
    while sign_test_p(d, 0) >= alpha:
        d += 1
    return d


def pct(xs: list[float], q: float) -> Optional[float]:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i]


def paired_outcomes(a: dict[str, Optional[bool]], b: dict[str, Optional[bool]]) -> dict:
    """a, b: ticket id -> pass (True), fail (False), or None (not scored). Only ids in both are compared."""
    ids = sorted(set(a) & set(b))
    out = {"b_wins": [], "a_wins": [], "both_pass": [], "both_fail": [], "unscored": []}
    for i in ids:
        x, y = a[i], b[i]
        if x is None or y is None:
            out["unscored"].append(i)
        elif y and not x:
            out["b_wins"].append(i)
        elif x and not y:
            out["a_wins"].append(i)
        elif x and y:
            out["both_pass"].append(i)
        else:
            out["both_fail"].append(i)
    w, l = len(out["b_wins"]), len(out["a_wins"])
    scored = len(ids) - len(out["unscored"])
    out["n"] = scored
    out["a_pass"] = len(out["a_wins"]) + len(out["both_pass"])
    out["b_pass"] = len(out["b_wins"]) + len(out["both_pass"])
    out["discordant"] = w + l
    out["p_value"] = round(sign_test_p(w, l), 4)
    out["min_wins_needed"] = min_wins_to_detect(w + l)
    return out


def ops(cost: list[float], latency_ms: list[float]) -> dict:
    """Cost and latency summary for one variant's per-ticket numbers."""
    c = [x for x in cost if x is not None]
    lat = [x for x in latency_ms if x is not None]
    mean = sum(c) / len(c) if c else None
    return {"cost_per_ticket": mean, "cost_per_1000": None if mean is None else round(mean * 1000, 2),
            "cost_total": round(sum(c), 6), "latency_p50_ms": pct(lat, 0.5), "latency_p95_ms": pct(lat, 0.95)}
