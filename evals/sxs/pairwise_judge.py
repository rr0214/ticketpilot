"""Pairwise (SxS) LLM judge for drafts: which of two replies to the same ticket should Sam rather send?

Used where there is no single right answer to score against, so "pass/fail per variant" misses the point:
two drafts can both be grounded and still differ in how well they answer.

  python -m evals.sxs.pairwise_judge evals/results/drafting_dev_20261209T171024Z_v2_haiku_think.jsonl \
      evals/results/drafting_dev_20261209T171004Z_v2_sonnet.jsonl --a haiku --b sonnet --set dev

Position bias control: every pair is judged twice, A-then-B and B-then-A. A win counts only when both orders
agree; otherwise it is a tie, and the number of order flips is reported as the judge's position-bias rate.
Pairs with identical text (holding templates) or no model draft are ties at $0, with no judge call.

Judge model: config/models.yaml -> pairwise_judge (Haiku 5.5 by default: about a cent per 30 pairs). Override
with --judge-model to check a stronger judge. Before trusting it, compare its picks with a person's
(python -m evals.sxs.human_picks).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel

from shared.llm import ROOT, Usage, client, model_config

from .adapters import load_jsonl
from .stats import sign_test_p

PROMPT_VERSION = "pairwise_draft_v1"
PROMPT = (Path(__file__).resolve().parent / "prompts" / f"{PROMPT_VERSION}.md").read_text()
PROMPT_SHA = hashlib.sha256(PROMPT.encode()).hexdigest()[:12]
UPSTREAM = {"dev": ROOT / "agents" / "drafting" / "evals" / "dev_upstream_v1.jsonl",
            "golden": ROOT / "agents" / "drafting" / "evals" / "golden_upstream_v1.jsonl"}
OUT = ROOT / "evals" / "results"


class PairVerdict(BaseModel):
    deciding_rule: Literal["grounding", "answers_question", "clarity", "none"]
    reason: str
    winner: Literal["1", "2", "tie"]


def _reply(sentences: list[dict]) -> str:
    return "\n".join(f"[{i}] {s['text']} {{{', '.join(s.get('citations', []))}}}" for i, s in enumerate(sentences, 1))


def pair_message(req: dict, first: list[dict], second: list[dict]) -> str:
    passages = "\n".join(f'<passage key="{c["citation_key"]}">\n{c["section_title"]}\n{c["content"]}\n</passage>'
                         for c in req.get("chunks", []))
    acts = "\n".join(f"- {p['tool']} {json.dumps({k: v for k, v in (p.get('args') or {}).items() if v not in (None, '')}, sort_keys=True)}"
                     " (PENDING approval)" for p in req.get("proposals", [])) or "none"
    return (f"<account>requester_role: {req.get('requester_role') or 'unknown'}</account>\n"
            f"<ticket>\nSubject: {req['subject']}\n\n{req['body']}\n</ticket>\n<passages>\n{passages}\n</passages>\n"
            f"<action>\n{acts}\n</action>\n<reply_1>\n{_reply(first)}\n</reply_1>\n<reply_2>\n{_reply(second)}\n</reply_2>")


def judge_once(c: anthropic.Anthropic, cfg: dict, req: dict, first: list[dict], second: list[dict]) -> dict:
    kwargs = dict(model=cfg["model"], max_tokens=cfg["max_tokens"],
                  system=[{"type": "text", "text": PROMPT, "cache_control": {"type": "ephemeral"}}],
                  messages=[{"role": "user", "content": pair_message(req, first, second)}],
                  output_format=PairVerdict)
    if cfg.get("thinking") == "disabled":
        kwargs["thinking"] = {"type": "disabled"}
    if cfg.get("effort"):
        kwargs["output_config"] = {"effort": cfg["effort"]}
    t0 = time.perf_counter()
    try:
        resp = c.messages.parse(**kwargs)
    except anthropic.APIError as e:
        return {"winner": None, "error": f"{type(e).__name__}: {e}", "cost_usd": 0.0, "latency_ms": 0}
    u = Usage.from_response(resp)
    out = {"cost_usd": u.cost_usd(cfg["pricing_per_mtok"]), "latency_ms": int((time.perf_counter() - t0) * 1000)}
    if resp.parsed_output is None:
        return {**out, "winner": None, "error": f"stop_reason={resp.stop_reason}"}
    return {**out, **resp.parsed_output.model_dump(), "error": None}


def combine(ab: dict, ba: dict) -> tuple[str, bool]:
    """ab: A shown as reply 1. ba: B shown as reply 1. Returns (verdict in A/B/tie terms, position_flip)."""
    v1 = {"1": "A", "2": "B", "tie": "tie"}.get(ab.get("winner"))
    v2 = {"1": "B", "2": "A", "tie": "tie"}.get(ba.get("winner"))
    if v1 is None or v2 is None:
        return "error", False
    if v1 == v2:
        return v1, False
    flip = v1 != "tie" and v2 != "tie"  # picked "whichever was first" (or second) both times: pure position bias
    return "tie", flip


def judge_pairs(path_a: Path, path_b: Path, set_name: str, cfg: dict, concurrency: int = 6) -> list[dict]:
    reqs = {r["id"]: r["request"] for r in load_jsonl(UPSTREAM[set_name])}
    a = {r["id"]: r for r in load_jsonl(path_a)}
    b = {r["id"]: r for r in load_jsonl(path_b)}
    ids = [i for i in reqs if i in a and i in b]
    c = client()

    def one(i: str) -> dict:
        ra, rb = a[i], b[i]
        row = {"id": i, "subject": reqs[i]["subject"], "a_body": ra.get("body"), "b_body": rb.get("body"),
               "a_blocked": ra.get("blocked"), "b_blocked": rb.get("blocked")}
        if not ra.get("model_called") or not rb.get("model_called"):
            return {**row, "verdict": "tie", "why": "no model draft in one or both (template or skipped)", "judged": False}
        if (ra.get("body") or "").strip() == (rb.get("body") or "").strip():
            return {**row, "verdict": "tie", "why": "identical text", "judged": False}
        if ra.get("blocked") != rb.get("blocked"):  # a blocked draft never reaches Sam: the other wins, no judge needed
            return {**row, "verdict": "B" if ra.get("blocked") else "A", "why": "the other draft was blocked by code checks",
                    "judged": False}
        ab = judge_once(c, cfg, reqs[i], ra["sentences"], rb["sentences"])
        ba = judge_once(c, cfg, reqs[i], rb["sentences"], ra["sentences"])
        v, flip = combine(ab, ba)
        return {**row, "verdict": v, "position_flip": flip, "judged": True, "ab": ab, "ba": ba,
                "why": ab.get("reason") if v != "tie" else f"order 1: {ab.get('winner')} ({ab.get('reason')}) / "
                                                           f"order 2: {ba.get('winner')} ({ba.get('reason')})",
                "cost_usd": ab.get("cost_usd", 0) + ba.get("cost_usd", 0)}

    judged_ids = [i for i in ids if a[i].get("model_called") and b[i].get("model_called")]
    first = [one(judged_ids[0])] if judged_ids else []  # warm the prompt cache before going parallel
    rest_ids = [i for i in ids if not judged_ids or i != judged_ids[0]]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rest = list(pool.map(one, rest_ids))
    by = {r["id"]: r for r in first + rest}
    return [by[i] for i in ids]


def summarize(rows: list[dict]) -> dict:
    wa = [r["id"] for r in rows if r["verdict"] == "A"]
    wb = [r["id"] for r in rows if r["verdict"] == "B"]
    judged = [r for r in rows if r.get("judged")]
    return {"n": len(rows), "a_wins": wa, "b_wins": wb, "ties": len([r for r in rows if r["verdict"] == "tie"]),
            "errors": [r["id"] for r in rows if r["verdict"] == "error"],
            "judged_pairs": len(judged), "position_flips": [r["id"] for r in judged if r.get("position_flip")],
            "p_value": round(sign_test_p(len(wb), len(wa)), 4),
            "rules": {k: sum(1 for r in judged if r["verdict"] in "AB" and r["ab"].get("deciding_rule") == k)
                      for k in ("grounding", "answers_question", "clarity")},
            "judge_cost_usd": round(sum(r.get("cost_usd", 0) for r in rows), 5)}


def render(s: dict, rows: list[dict], la: str, lb: str, judge: str) -> str:
    out = [f"# Pairwise SxS (drafts): {la} vs {lb}", "",
           f"Judge `{judge}`, each pair judged in both orders. **{lb} won {len(s['b_wins'])}, {la} won "
           f"{len(s['a_wins'])}, {s['ties']} ties** of {s['n']} tickets. Sign test p = {s['p_value']}"
           + (" (unlikely to be luck)." if s["p_value"] < 0.05 else " (not distinguishable from noise)."), "",
           f"Judge position bias: {len(s['position_flips'])} of {s['judged_pairs']} judged pairs flipped with the order "
           f"({', '.join(s['position_flips']) or 'none'}); those count as ties. Deciding rule for wins: {s['rules']}. "
           f"Judge cost ${s['judge_cost_usd']}." + (f" Errors: {s['errors']}." if s["errors"] else ""), "",
           "| Ticket | Subject | Winner | Why |", "|---|---|---|---|"]
    name = {"A": la, "B": lb, "tie": "tie", "error": "error"}
    for r in rows:
        out.append(f"| {r['id']} | {r['subject'][:45]} | {name[r['verdict']]} | {(r.get('why') or '')[:220].replace('|', '/')} |")
    out += ["", "Before trusting these picks, check the judge against a person: `python -m evals.sxs.human_picks make ...`."]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("--a", dest="la", default="A")
    ap.add_argument("--b", dest="lb", default="B")
    ap.add_argument("--set", choices=list(UPSTREAM), default="dev")
    ap.add_argument("--judge-model", help="override config/models.yaml pairwise_judge.model")
    ap.add_argument("--concurrency", type=int, default=6)
    args = ap.parse_args()
    cfg = model_config("pairwise_judge")
    if args.judge_model and args.judge_model != cfg["model"]:
        cfg = {**cfg, **cfg["compare"][args.judge_model], "model": args.judge_model}
    rows = judge_pairs(args.a, args.b, args.set, cfg, args.concurrency)
    s = summarize(rows)
    judge = f"{cfg['model']}/{PROMPT_VERSION}@{PROMPT_SHA}"
    stem = f"sxs_pairwise_{args.set}_{args.la}_vs_{args.lb}_{cfg['model'].split('-')[1]}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{stem}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (OUT / f"{stem}.json").write_text(json.dumps({"a": args.la, "b": args.lb, "a_file": str(args.a), "b_file": str(args.b),
                                                  "judge": judge, **s}, indent=2))
    md = render(s, rows, args.la, args.lb, judge)
    (OUT / f"{stem}.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
