"""Score Rebecca's blind real-vs-generated calls. $0.

    python -m evals.realism.score "1 R, 2 G, 3 G, ..."

Reports accuracy and an exact one-sided binomial p-value against guessing (p=0.5). Bar (pre-registered in
evals/realism/README.md): 14/20 or more correct = the generator is detectable -> fix the tell or upgrade the model.
"""
from __future__ import annotations

import json
import re
import sys
from math import comb
from pathlib import Path

KEY = Path(__file__).resolve().parent / "blind_test_v1.key.json"


def main(answer: str) -> int:
    key = {k["n"]: k for k in json.loads(KEY.read_text())}
    calls = {int(n): c.upper() for n, c in re.findall(r"(\d+)\s*[:=]?\s*([RGrg])", answer)}
    n = len(calls)
    right = [i for i, c in calls.items() if (c == "R") == (key[i]["truth"] == "real")]
    k = len(right)
    p = sum(comb(n, j) for j in range(k, n + 1)) / 2 ** n if n else 1.0
    caught = [i for i in right if key[i]["truth"] == "generated"]
    fooled = [i for i, c in calls.items() if key[i]["truth"] == "generated" and c == "R"]
    print(f"{k}/{n} correct ({k / max(n, 1):.0%}), p = {p:.3f} vs guessing")
    print(f"generated tickets you spotted: {sorted(caught)}; generated tickets you called real: {sorted(fooled)}")
    print("verdict:", "DETECTABLE: find the tell in the spotted ones" if k >= 14 else "PASSES: indistinguishable at n=20")
    return 0


if __name__ == "__main__":
    sys.exit(main(" ".join(sys.argv[1:])))
