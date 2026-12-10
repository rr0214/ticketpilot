"""Human SxS picks: a small blinded sample a person judges, then judge-vs-human agreement.

Why: an LLM judge is a measuring instrument. Before its pairwise picks decide anything, check it agrees with
the person whose taste it stands in for. Each judge here also prefers drafts from its own model family
(see evals/sxs/README.md), which only a human tiebreak can expose.

  python -m evals.sxs.human_picks make A.jsonl B.jsonl --set dev --name haiku_vs_sonnet_dev --n 10
      -> evals/sxs/human/<name>/pairs.md  (read this: ticket, passages, Draft X, Draft Y)
         evals/sxs/human/<name>/picks.csv (fill the pick column: X, Y or tie, plus an optional note)
         evals/sxs/human/<name>/key.json  (which draft is which: do not open before picking)
  python -m evals.sxs.human_picks score --name haiku_vs_sonnet_dev --judge evals/results/sxs_pairwise_...jsonl [...]

Blinding: X/Y is a seeded coin flip per pair, so the person cannot learn "X is always the expensive model".
Sampled only from pairs the judge actually reads (both drafts real, different, neither blocked).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

from .adapters import load_jsonl
from .pairwise_judge import UPSTREAM

HUMAN = Path(__file__).resolve().parent / "human"


def eligible(a: dict, b: dict) -> bool:
    return (a.get("model_called") and b.get("model_called") and not a.get("blocked") and not b.get("blocked")
            and (a.get("body") or "").strip() != (b.get("body") or "").strip())


def make(path_a: Path, path_b: Path, set_name: str, name: str, n: int, seed: int) -> Path:
    reqs = {r["id"]: r["request"] for r in load_jsonl(UPSTREAM[set_name])}
    a = {r["id"]: r for r in load_jsonl(path_a)}
    b = {r["id"]: r for r in load_jsonl(path_b)}
    ids = [i for i in reqs if i in a and i in b and eligible(a[i], b[i])]
    rng = random.Random(seed)
    sample = sorted(rng.sample(ids, min(n, len(ids))), key=ids.index)
    d = HUMAN / name
    d.mkdir(parents=True, exist_ok=True)
    key, md = {}, [f"# Which reply should Sam send? ({len(sample)} pairs)", "",
                   "For each ticket, read both drafts and pick the one you would rather send to the merchant: "
                   "`X`, `Y` or `tie`. Same order of concerns as the judge: first, does it say anything the passages "
                   "don't support or promise money moves? Then, does it answer the question? Then, is it clear? "
                   "Write your picks in `picks.csv` (or just reply in chat, e.g. `1 X, 2 tie, 3 Y`).", ""]
    for k, i in enumerate(sample, 1):
        x_is_a = rng.random() < 0.5
        key[str(k)] = {"ticket": i, "X": "A" if x_is_a else "B", "Y": "B" if x_is_a else "A"}
        x, y = (a[i], b[i]) if x_is_a else (b[i], a[i])
        r = reqs[i]
        passages = "\n\n".join(f"**{c['citation_key']}** {c['section_title']}: {c['content']}" for c in r.get("chunks", []))
        acts = "; ".join(f"{p['tool']} (PENDING approval)" for p in r.get("proposals", [])) or "none"
        md += [f"## {k}. {i}: {r['subject']}", "", "> " + r["body"].replace("\n", "\n> "), "",
               f"Requester role: {r.get('requester_role') or 'unknown'}. Proposed action: {acts}.", "",
               "<details><summary>Passages the drafter was given</summary>", "", passages or "none", "", "</details>", "",
               "**Draft X**", "", "> " + (x["body"] or "").replace("\n", "\n> "), "",
               "**Draft Y**", "", "> " + (y["body"] or "").replace("\n", "\n> "), "", "---", ""]
    (d / "pairs.md").write_text("\n".join(md))
    (d / "key.json").write_text(json.dumps({"a_file": str(path_a), "b_file": str(path_b), "set": set_name,
                                            "seed": seed, "pairs": key}, indent=2))
    with (d / "picks.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "ticket", "pick", "note"])
        for k, v in key.items():
            w.writerow([k, v["ticket"], "", ""])
    return d


def agreement(human: dict[str, str], judge: dict[str, str]) -> dict:
    """human, judge: ticket -> 'A' | 'B' | 'tie'. Exact agreement, and agreement where the person had a preference."""
    ids = [i for i in human if i in judge]
    same = [i for i in ids if human[i] == judge[i]]
    decisive = [i for i in ids if human[i] != "tie"]
    return {"n": len(ids), "agree": len(same), "agree_rate": round(len(same) / len(ids), 3) if ids else None,
            "decisive_n": len(decisive), "decisive_agree": sum(1 for i in decisive if judge[i] == human[i]),
            "opposite": [i for i in ids if {human[i], judge[i]} == {"A", "B"}],
            "disagree": {i: {"human": human[i], "judge": judge[i]} for i in ids if human[i] != judge[i]}}


def score(name: str, judges: list[Path]) -> str:
    d = HUMAN / name
    key = json.loads((d / "key.json").read_text())["pairs"]
    human = {}
    with (d / "picks.csv").open() as f:
        for row in csv.DictReader(f):
            p = (row["pick"] or "").strip().upper()
            if p:
                human[key[row["pair"]]["ticket"]] = "tie" if p == "TIE" else key[row["pair"]][p]
    out = [f"# Judge vs human picks: {name}", "", f"{len(human)} of {len(key)} pairs picked.", "",
           "| Judge | Same pick | Where you had a preference | Opposite picks |", "|---|---|---|---|"]
    res = {}
    for j in judges:
        verdicts = {r["id"]: r["verdict"] for r in load_jsonl(j)}
        a = agreement(human, verdicts)
        res[j.name] = a
        out.append(f"| `{j.stem}` | {a['agree']}/{a['n']} | {a['decisive_agree']}/{a['decisive_n']} | "
                   f"{', '.join(a['opposite']) or 'none'} |")
    (d / "agreement.json").write_text(json.dumps({"human": human, "judges": res}, indent=2))
    out += ["", "Opposite picks are the ones to read first: the judge chose the draft you rejected."]
    md = "\n".join(out) + "\n"
    (d / "agreement.md").write_text(md)
    return md


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("a", type=Path)
    m.add_argument("b", type=Path)
    m.add_argument("--set", choices=list(UPSTREAM), default="dev")
    m.add_argument("--name", required=True)
    m.add_argument("--n", type=int, default=10)
    m.add_argument("--seed", type=int, default=7)
    s = sub.add_parser("score")
    s.add_argument("--name", required=True)
    s.add_argument("--judge", type=Path, action="append", required=True)
    args = ap.parse_args()
    if args.cmd == "make":
        print(make(args.a, args.b, args.set, args.name, args.n, args.seed))
    else:
        print(score(args.name, args.judge))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
