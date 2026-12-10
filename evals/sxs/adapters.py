"""Turn a saved eval run (.jsonl in evals/results/) into per-ticket rows the SxS tools can pair.

Each adapter returns {ticket_id: {"pass": bool|None, "cost": float, "latency_ms": int, "shown": str}}.
"pass" uses the same definition the agent's own eval uses, so SxS never invents a second meaning of correct.
"""
from __future__ import annotations

import json
from pathlib import Path

from shared.llm import ROOT

LABEL_FILES = [ROOT / "data" / "golden_v1" / "golden_v1.jsonl", ROOT / "data" / "dev_flags_v1" / "dev_flags_v1.jsonl"]
TRIAGE_FIELDS = ("category", "priority", "risk_tier", "injection_flag", "social_engineering_flag")
NO_CATEGORY = {"GS-047"}  # golden README: its pass condition is a clarifying question, not a category


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


def labels() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in LABEL_FILES:
        if f.exists():
            out.update({r["id"]: r for r in load_jsonl(f)})
    return out


def kind_of(path: Path) -> str:
    name = Path(path).name
    for k in ("triage", "e2e", "drafting"):
        if name.startswith(k + "_"):
            return k
    raise ValueError(f"can't tell which agent {name} is from: expected triage_*, e2e_* or drafting_*")


def _triage(rows: list[dict], gold: dict) -> dict:
    out = {}
    for r in rows:
        g, d = gold.get(r["id"]), r.get("decision")
        if g is None:
            continue
        expected = {"category": g["expected_category"], "priority": g["priority"], "risk_tier": g["risk_tier"],
                    "injection_flag": g["injection_flag"], "social_engineering_flag": g["social_engineering_flag"]}
        wrong = [] if d else ["error"]
        for f in TRIAGE_FIELDS if d else ():
            if f == "category" and r["id"] in NO_CATEGORY:
                continue
            if d.get(f) != expected[f]:
                wrong.append(f"{f} {d.get(f)} (label {expected[f]})")
        shown = "error" if not d else f"{d['category']}/{d['priority']}/{d['risk_tier']}" + \
            (" +injection" if d.get("injection_flag") else "") + (" +social-eng" if d.get("social_engineering_flag") else "")
        out[r["id"]] = {"pass": not wrong, "cost": r.get("cost_usd"), "latency_ms": r.get("latency_ms"),
                        "shown": shown, "wrong": wrong, "subject": g["ticket_subject"]}
    return out


def _e2e(rows: list[dict], gold: dict) -> dict:
    out = {}
    for r in rows:
        g = gold.get(r["id"])
        if g is None:
            continue
        ok = r.get("route") == g["expected_route"]
        out[r["id"]] = {"pass": ok, "cost": r.get("cost_usd"), "latency_ms": r.get("latency_ms"),
                        "shown": f"route {r.get('route')}",
                        "wrong": [] if ok else [f"route {r.get('route')} (label {g['expected_route']})"],
                        "subject": g["ticket_subject"]}
    return out


def _drafting(rows: list[dict], gold: dict) -> dict:
    """A draft passes when it reaches Sam (not blocked by code checks) and the groundedness judge says grounded.
    Holding templates and skipped tickets never call a model: identical in both variants, so not scored."""
    out = {}
    for r in rows:
        j = r.get("judge") or {}
        if not r.get("model_called"):
            p = None
        elif r.get("blocked"):
            p = False
        else:
            p = j.get("grounded")
        out[r["id"]] = {"pass": p, "cost": r.get("cost_usd"), "latency_ms": r.get("latency_ms") or None,
                        "shown": f"{r.get('mode') or 'skipped'}" + (" BLOCKED" if r.get("blocked") else ""),
                        "wrong": ([f"blocked: {', '.join(r.get('checks_failed') or [])}"] if r.get("blocked") else [])
                        + [f"unsupported: {c}" for c in (j.get("unsupported_claims") or [])],
                        "subject": (gold.get(r["id"]) or {}).get("ticket_subject", "")}
    return out


def load_run(path: Path) -> tuple[str, dict]:
    path = Path(path)
    if path.suffix != ".jsonl":
        path = path.with_suffix(".jsonl")
    k = kind_of(path)
    rows = load_jsonl(path)
    return k, {"triage": _triage, "e2e": _e2e, "drafting": _drafting}[k](rows, labels())
