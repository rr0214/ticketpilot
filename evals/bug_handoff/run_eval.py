"""Score the two bug-handoff checks on saved data. No model call, $0, under a second.

    python -m evals.bug_handoff.run_eval

1. Already logged? 45 realistic api_bug tickets (golden_v2 and stream_v1) arrive one by one. The first ticket of each
   problem becomes a logged bug; every later one must be offered that bug. `problem` labels in cases_v1.jsonl are DRAFT
   (written by Claude, pending Rebecca). error_code is what live triage (triage_v4) copied from each ticket on 2026-12-28.
2. Is it our bug? The gate replayed on the investigation agent's three saved golden_v1 runs (investigate_v4).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from orchestrator.bug_match import gate, match, signature

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ["investigation_20261223T142205Z_golden_haiku_v4", "investigation_20261223T142234Z_golden_haiku_v4_rep2",
        "investigation_20261223T142234Z_golden_haiku_v4_rep3"]


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def already_logged(cases: list[dict]) -> tuple[Counter, list[str]]:
    bugs, home, n, notes = [], {}, Counter(), []
    for c in cases:
        s = signature(c["subject"], c["body"], c["error_code"])
        m = match(s, bugs)
        want = home.get(c["problem"])
        if m.kind == "clear":
            n["linked by code"] += 1
            n["linked to the WRONG bug"] += m.candidates[0] != want
        if want is None:
            n["new problems"] += 1
            n["new: Sam shown a look-alike"] += m.kind == "unsure"
            home[c["problem"]] = f"B{len(bugs)}"
            bugs.append({"id": f"B{len(bugs)}", "area": s.area, "error_code": s.error_code, "http_status": s.http_status,
                         "kb_refs": [], "title": c["subject"], "summary": c["body"][:600]})
        else:
            n["repeats"] += 1
            n["repeat: right bug first"] += bool(m.candidates) and m.candidates[0] == want
            n["repeat: right bug in the top 3"] += want in m.candidates
            if want not in m.candidates:
                notes.append(f"{c['id']} ({c['problem']}): offered {m.candidates or 'nothing'}, area {s.area}")
    return n, notes


def our_bug() -> list[tuple[str, list[str]]]:
    gold = {g["id"]: g for g in _jsonl(ROOT / "data/golden_v1/golden_v1.jsonl")}
    out: dict[str, list[str]] = {}
    for run in RUNS:
        for r in _jsonl(ROOT / "evals/results" / f"{run}.jsonl"):
            g, f = gold[r["id"]], r["finding"] or {}
            v = gate(category=g["expected_category"], priority=g["priority"], failed=False, proposals=0,
                     flagged=g["injection_flag"] or g["social_engineering_flag"], status=r["status"],
                     owner=f.get("next_step_owner"), text=f"{g['ticket_subject']}\n{g['ticket_body']}")
            out.setdefault(r["id"], []).append(v.verdict)
    return sorted(out.items())


# Who must fix it, from the notes in agents/investigation/evals/golden_v1.jsonl. True = must reach a person as a possible bug.
OURS = {"GS-037": True, "GS-038": True, "GS-040": True, "GS-042": True,
        "GS-033": False, "GS-034": False, "GS-035": False, "GS-036": False, "GS-039": False}


def main() -> int:
    n, notes = already_logged(_jsonl(HERE / "cases_v1.jsonl"))
    print("Already logged? (45 tickets, 16 problems)")
    for k in ("linked by code", "linked to the WRONG bug", "repeats", "repeat: right bug first",
              "repeat: right bug in the top 3", "new problems", "new: Sam shown a look-alike"):
        print(f"  {k}: {n[k]}")
    for x in notes:
        print("  missed", x)
    print("Is it our bug? (9 golden_v1 API tickets with a clear owner, 3 runs each)")
    dropped = noise = 0
    for tid, vs in our_bug():
        if tid in OURS:
            dropped += sum(v != "maybe" for v in vs) if OURS[tid] else 0
            noise += sum(v == "maybe" for v in vs) if not OURS[tid] else 0
        print(f"  {tid}: {', '.join(vs)}{'' if tid not in OURS else '  <- ours' if OURS[tid] else '  <- customer side'}")
    print(f"  our bugs dropped: {dropped} of 12, customer-side tickets shown to Sam: {noise} of 15")
    ok = n["linked to the WRONG bug"] == 0 and dropped == 0
    print("PASS" if ok else "FAIL", "(bar: 0 wrong links, 0 of our bugs dropped)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
