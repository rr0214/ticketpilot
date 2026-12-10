"""SxS compare: two saved runs of the same eval, paired ticket by ticket. No model calls ($0).

  python -m evals.sxs.compare evals/results/e2e_20261209T172249Z_kb5_realdraft.jsonl \
      evals/results/e2e_20261209T173430Z_triage_v4.jsonl --a triage_v3 --b triage_v4 \
      --aa evals/results/e2e_20261209T172129Z_kb5.jsonl

  --aa   a second run of variant A with nothing changed (an "A/A" run). Tickets that flip between two
         identical runs are the noise floor: a B win smaller than that is not evidence.

Writes evals/results/sxs_<kind>_<a>_vs_<b>.{md,json}. Never blocks a release by itself: the ship bar is a
person's call, this only puts the evidence in one place.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from shared.llm import ROOT

from .adapters import load_run
from .stats import min_discordant_to_detect, ops, paired_outcomes

OUT = ROOT / "evals" / "results"


def flips(a: dict, a2: dict) -> list[str]:
    return sorted(i for i in set(a) & set(a2)
                  if a[i]["pass"] is not None and a2[i]["pass"] is not None and a[i]["pass"] != a2[i]["pass"])


def compare(path_a: Path, path_b: Path, aa: Path | None = None) -> dict:
    ka, a = load_run(path_a)
    kb, b = load_run(path_b)
    if ka != kb:
        raise SystemExit(f"different evals: {ka} vs {kb}")
    po = paired_outcomes({i: r["pass"] for i, r in a.items()}, {i: r["pass"] for i, r in b.items()})
    ids = sorted(set(a) & set(b))
    res = {"kind": ka, "a_file": str(path_a), "b_file": str(path_b), "paired": po,
           "ops": {"a": ops([a[i]["cost"] for i in ids], [a[i]["latency_ms"] for i in ids]),
                   "b": ops([b[i]["cost"] for i in ids], [b[i]["latency_ms"] for i in ids])},
           "min_discordant_ever_significant": min_discordant_to_detect(),
           "detail": {i: {"a": a[i], "b": b[i]} for i in po["a_wins"] + po["b_wins"]}}
    if aa:
        _, a2 = load_run(aa)
        f = flips(a, a2)
        res["aa"] = {"file": str(aa), "flips": f, "n": len(set(a) & set(a2)),
                     "detail": {i: {"run1": a[i]["shown"], "run2": a2[i]["shown"]} for i in f}}
    return res


def _usd(x):
    return "n/a" if x is None else f"${x:.5f}"


def _ms(x):
    return "n/a" if x is None else f"{x / 1000:.1f} s"


def render(res: dict, la: str, lb: str) -> str:
    p, oa, ob = res["paired"], res["ops"]["a"], res["ops"]["b"]
    w, l = len(p["b_wins"]), len(p["a_wins"])
    sig = p["p_value"] < 0.05
    plain = (f"**{lb} passed {p['b_pass']}/{p['n']}, {la} passed {p['a_pass']}/{p['n']}.** They disagreed on "
             f"{p['discordant']} ticket(s): {lb} won {w}, {la} won {l}. ")
    if p["discordant"] == 0:
        plain += "No disagreements, so this eval cannot tell them apart on quality."
    elif sig:
        plain += f"Exact McNemar p = {p['p_value']}: unlikely to be luck at this sample size."
    else:
        need = p["min_wins_needed"]
        plain += (f"Exact McNemar p = {p['p_value']}: **not distinguishable from noise** at this sample size. "
                  + (f"With {p['discordant']} disagreements, {lb} would need to win {need} of them to be significant. "
                     if need else f"{p['discordant']} disagreements can never be significant; the minimum is "
                                  f"{res['min_discordant_ever_significant']} (all won by one side). "))
    if "aa" in res:
        plain += (f"Noise floor: re-running {la} with nothing changed flipped {len(res['aa']['flips'])} ticket(s) "
                  f"({', '.join(res['aa']['flips']) or 'none'}).")
    cost_ratio = (ob["cost_per_ticket"] / oa["cost_per_ticket"]) if oa["cost_per_ticket"] and ob["cost_per_ticket"] else None
    out = [f"# SxS ({res['kind']}): {la} vs {lb}", "", plain, "",
           f"A = `{res['a_file']}`  ", f"B = `{res['b_file']}`", "",
           "| | " + la + " (A) | " + lb + " (B) |", "|---|---|---|",
           f"| Passed | {p['a_pass']}/{p['n']} | {p['b_pass']}/{p['n']} |",
           f"| Won (passed where the other failed) | {l} | {w} |",
           f"| Cost per ticket | {_usd(oa['cost_per_ticket'])} | {_usd(ob['cost_per_ticket'])}"
           + (f" ({cost_ratio:.2f}x)" if cost_ratio else "") + " |",
           f"| Cost per 1,000 tickets | ${oa['cost_per_1000']} | ${ob['cost_per_1000']} |",
           f"| Latency p50 / p95 | {_ms(oa['latency_p50_ms'])} / {_ms(oa['latency_p95_ms'])} | "
           f"{_ms(ob['latency_p50_ms'])} / {_ms(ob['latency_p95_ms'])} |", "",
           f"Both passed: {len(p['both_pass'])}. Both failed: {len(p['both_fail'])} "
           f"({', '.join(p['both_fail']) or 'none'}). Not scored: {len(p['unscored'])}.", "",
           "## Tickets where they disagree", "",
           "| Ticket | Subject | Winner | " + la + " | " + lb + " | Loser's error |", "|---|---|---|---|---|---|"]
    for i in p["b_wins"] + p["a_wins"]:
        d = res["detail"][i]
        winner, loser = (lb, d["a"]) if i in p["b_wins"] else (la, d["b"])
        out.append(f"| {i} | {d['a']['subject'][:50]} | {winner} | {d['a']['shown']} | {d['b']['shown']} | "
                   f"{'; '.join(loser['wrong'])[:160].replace('|', '/')} |")
    if "aa" in res and res["aa"]["flips"]:
        out += ["", f"## Noise floor: {la} run twice", "", f"Second run: `{res['aa']['file']}`"
                + (f" ({res['aa']['note']})" if res["aa"].get("note") else ""), "",
                "| Ticket | Run 1 | Run 2 |", "|---|---|---|"]
        out += [f"| {i} | {v['run1']} | {v['run2']} |" for i, v in res["aa"]["detail"].items()]
    out += ["", "How to read this: only the disagreement rows are evidence. A ship decision weighs the wins and "
            "losses by severity (a Sev-1 loss outweighs any number of Sev-3 wins), then the cost and latency "
            "columns. That weighing is a person's call; this report does not make it."]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("--a", dest="la", default="A")
    ap.add_argument("--b", dest="lb", default="B")
    ap.add_argument("--aa", type=Path, help="a second run of A with nothing changed (noise floor)")
    ap.add_argument("--aa-note", default="", help="what, if anything, differed in the --aa run")
    args = ap.parse_args()
    res = compare(args.a, args.b, args.aa)
    if args.aa:
        res["aa"]["note"] = args.aa_note
    stem = f"sxs_{res['kind']}_{args.la}_vs_{args.lb}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{stem}.json").write_text(json.dumps({"a": args.la, "b": args.lb, **res}, indent=2, default=str))
    md = render(res, args.la, args.lb)
    (OUT / f"{stem}.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
