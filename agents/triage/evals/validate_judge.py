"""Validate the rationale judge against hand labels: a judge is only trusted once its own error rates are known.

    python -m agents.triage.evals.validate_judge

TPR = share of ungrounded rationales the judge catches (the error we care about).
TNR = share of grounded rationales it passes (false alarms cost reviewer time and trust).
"""
from __future__ import annotations

import json
import sys

from shared.llm import ROOT

from .judge import PROMPT_SHA, PROMPT_VERSION, judge_many

LABELS = ROOT / "data" / "judge_labels_v1" / "rationale_labels.jsonl"


def main() -> int:
    rows = [json.loads(l) for l in LABELS.read_text().splitlines() if l.strip()]
    verdicts = judge_many(rows)
    tp = sum(1 for r, v in zip(rows, verdicts) if not r["grounded"] and v["grounded"] is False)
    fn = sum(1 for r, v in zip(rows, verdicts) if not r["grounded"] and v["grounded"] is not False)
    tn = sum(1 for r, v in zip(rows, verdicts) if r["grounded"] and v["grounded"] is True)
    fp = sum(1 for r, v in zip(rows, verdicts) if r["grounded"] and v["grounded"] is not True)
    cost = sum(v.get("cost_usd", 0.0) for v in verdicts)
    out = {"judge_prompt": f"{PROMPT_VERSION}@{PROMPT_SHA}", "n": len(rows), "tpr": tp / (tp + fn), "tnr": tn / (tn + fp),
           "tp": tp, "fn": fn, "tn": tn, "fp": fp, "cost_usd": round(cost, 5),
           "disagreements": [{"id": r["id"], "label": r["grounded"], "judge": v["grounded"],
                              "claims": v.get("unsupported_claims"), "error": v.get("error")}
                             for r, v in zip(rows, verdicts) if v["grounded"] is not r["grounded"]]}
    (ROOT / "evals" / "results" / "judge_validation_rationale_v1.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
