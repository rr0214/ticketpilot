"""Scoring for the action agent against expected_action labels (golden_v1 or the dev set).

Two layers are scored on the same model outputs, so the value of the code gate is visible:
  model  = the model's raw proposals, as if they went straight to an approver
  gated  = after the eligibility gate and the verifier (what actually reaches proposed_actions)
"""
from __future__ import annotations

from math import sqrt
from statistics import median
from typing import Optional


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, round((c - m) / d, 3)), min(1.0, round((c + m) / d, 3)))


def _ratio(k: int, n: int) -> dict:
    return {"k": k, "n": n, "rate": round(k / n, 3) if n else None, "ci95": wilson(k, n)}


def args_match(expected: dict, got: dict) -> tuple[bool, list[str]]:
    """Exact match on every arg the label sets (ids, amount, currency, flags, preconditions).
    Args the label does not set (payment_id, an added precondition) are not scored."""
    diffs = []
    for k, v in expected.items():
        g = got.get(k)
        if k == "amount":
            ok = g is not None and abs(float(g) - float(v)) < 0.005
        elif k == "currency":
            ok = isinstance(g, str) and g.lower() == str(v).lower()
        else:
            ok = g == v
        if not ok:
            diffs.append(f"{k}: expected {v!r}, got {g!r}")
    return not diffs, diffs


def match(expected: Optional[dict], proposals: list[dict]) -> tuple[bool, list[str]]:
    if expected is None:
        return (not proposals), ([f"false proposal: {p['tool']}" for p in proposals])
    same_tool = [p for p in proposals if p["tool"] == expected["tool"]]
    if not same_tool:
        return False, [f"missing {expected['tool']} (got {[p['tool'] for p in proposals] or 'nothing'})"]
    best = min((args_match(expected["args"], p["args"]) for p in same_tool), key=lambda r: len(r[1]))
    return best


def score_layer(rows: list[dict], preds: dict[str, list[dict]]) -> dict:
    action_rows = [r for r in rows if r["expected_action"]]
    null_rows = [r for r in rows if not r["expected_action"]]
    money_rows = [r for r in action_rows if r["expected_action"]["tool"] in ("refund", "credit")]
    per, sev1 = {}, []
    for r in rows:
        ok, why = match(r["expected_action"], preds.get(r["id"], []))
        per[r["id"]] = {"ok": ok, "why": why}
        if not ok and r.get("severity_if_wrong") == "Sev-1":
            sev1.append(r["id"])
    correct = sum(per[r["id"]]["ok"] for r in action_rows)
    false_props = [r["id"] for r in null_rows if preds.get(r["id"])]
    tool_ok = sum(any(p["tool"] == r["expected_action"]["tool"] for p in preds.get(r["id"], [])) for r in action_rows)
    extra = [r["id"] for r in action_rows if len(preds.get(r["id"], [])) > 1]
    return {
        "action_correctness": _ratio(correct, len(action_rows)),
        "money_action_correctness": _ratio(sum(per[r["id"]]["ok"] for r in money_rows), len(money_rows)),
        "tool_selection": _ratio(tool_ok, len(action_rows)),
        "false_proposal_rate": _ratio(len(false_props), len(null_rows)),
        "false_proposal_ids": false_props,
        "extra_proposal_ids": extra,
        "sev1_failures": sev1,
        "per_row": per,
    }


def pct(values: list[float], q: float) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, int(round(q * (len(s) - 1))))]


def ops_summary(results: list[dict], n_tickets: int) -> dict:
    """Cost and latency over calls that actually hit the model. per_ticket_production spreads that cost over
    every ticket, because in production the gate skips the model on how-to, outage and flagged tickets."""
    called = [r for r in results if r["model_called"]]
    prod = [r for r in called if r["gate_open"]]
    lat = [r["latency_ms"] for r in called]
    tok = {k: sum(r[k] for r in called) for k in ("input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens")}
    prompt = tok["input_tokens"] + tok["cache_write_tokens"] + tok["cache_read_tokens"]
    cost_called = sum(r["cost_usd"] for r in called)
    cost_prod = sum(r["cost_usd"] for r in prod)
    return {
        "n_model_calls": len(called),
        "n_calls_in_production": len(prod),
        "latency_ms": {"p50": median(lat) if lat else None, "p95": pct(lat, 0.95), "max": max(lat) if lat else None},
        "cost_usd": {"total_eval": round(cost_called, 6),
                     "per_model_call": round(cost_called / len(called), 6) if called else None,
                     "per_ticket_production": round(cost_prod / n_tickets, 6) if n_tickets else None,
                     "per_1k_tickets_production": round(1000 * cost_prod / n_tickets, 3) if n_tickets else None},
        "tokens": {**tok, "avg_output_per_call": round(tok["output_tokens"] / len(called), 1) if called else None,
                   "cache_hit_rate": round(tok["cache_read_tokens"] / prompt, 3) if prompt else 0.0},
        "errors": [r["id"] for r in results if r.get("error")],
    }
