"""Validate the draft judge before trusting it: planted errors must fail, clean drafts must pass.

judge_check_v1.jsonl = 10 real dev-set drafts (Sonnet 5.5, draft_v2) that Claude read line by line against their
passages (labels pending Rebecca's review), plus 12 copies of those drafts with ONE planted error each: a wrong
number or window, a contradicted rule, an invented step or screen, a promised refund or credit, date reasoning
the ticket does not support. Planted labels are true by construction.

  python -m agents.drafting.evals.validate_judge    # ~22 Sonnet calls, about 6 cents
Writes evals/results/judge_validation_draft_<prompt>.json. Bar to use the judge as a gate: TPR >= 90%, TNR >= 90%.
"""
from __future__ import annotations

import json
from pathlib import Path

from shared.llm import ROOT

from .judge import PROMPT_SHA, PROMPT_VERSION, judge_many
from .run_eval import load

HERE = Path(__file__).resolve().parent


def main() -> None:
    items = [json.loads(x) for x in (HERE / "judge_check_v1.jsonl").read_text().splitlines() if x.strip()]
    req = {r["id"]: r["request"] for r in load("dev")}
    verdicts = judge_many([(req[i["base_id"]], i["sentences"]) for i in items])
    rows, tp = [], {"tp": 0, "fn": 0, "tn": 0, "fp": 0}
    for i, v in zip(items, verdicts):
        bad_pred = v.get("grounded") is False
        key = ("tp" if bad_pred else "fn") if not i["label_grounded"] else ("fp" if bad_pred else "tn")
        tp[key] += 1
        rows.append({"id": i["id"], "planted": i["planted"], "label_grounded": i["label_grounded"],
                     "judge_grounded": v.get("grounded"), "unsupported": v.get("unsupported_claims"),
                     "action_promised": v.get("action_promised"), "outcome": key})
    tpr = tp["tp"] / max(1, tp["tp"] + tp["fn"])
    tnr = tp["tn"] / max(1, tp["tn"] + tp["fp"])
    out = {"judge": f"{PROMPT_VERSION}@{PROMPT_SHA}", "tpr": round(tpr, 3), "tnr": round(tnr, 3), **tp,
           "cost_usd": round(sum(v.get("cost_usd", 0) for v in verdicts), 4), "rows": rows}
    (ROOT / "evals" / "results" / f"judge_validation_draft_{PROMPT_VERSION}.json").write_text(json.dumps(out, indent=1))
    print(f"TPR {tpr:.0%} ({tp['tp']}/{tp['tp'] + tp['fn']}), TNR {tnr:.0%} ({tp['tn']}/{tp['tn'] + tp['fp']}), ${out['cost_usd']}")
    for r in rows:
        if r["outcome"] in ("fn", "fp"):
            print(r["outcome"].upper(), r["id"], r["planted"], r["unsupported"])


if __name__ == "__main__":
    main()
