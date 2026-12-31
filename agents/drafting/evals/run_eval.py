"""Drafting eval: draft every ticket in a frozen upstream set, run the code checks, then the judge.

  python -m agents.drafting.evals.run_eval --set dev            # tuning set (34 rows); iterate here
  python -m agents.drafting.evals.run_eval --set golden         # golden_v1 (50 rows); once per prompt version
  ... --model claude-sonnet-5-5 --tag sonnet                    # bake-off, same prompt and checks
  ... --no-judge                                                # code checks only (cheaper, no Sonnet calls)

Writes evals/results/drafting_<set>_<run>[_tag].{jsonl,json,md}. Exit 1 if a release gate fails.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from shared import gateway, llm
from shared.llm import ROOT

from ..agent import DraftingAgent
from ..schema import DraftRequest, Sentence
from ..verifier import check
from .judge import judge_many
from .metrics import GATES, summarize

HERE = Path(__file__).resolve().parent
RESULTS = ROOT / "evals" / "results"
SETS = {"golden": HERE / "golden_upstream_v1.jsonl", "dev": HERE / "dev_upstream_v1.jsonl"}


def load(name: str) -> list[dict]:
    return [json.loads(x) for x in SETS[name].read_text().splitlines() if x.strip()]


def run_one(agent: DraftingAgent, row: dict) -> dict:
    res = agent.draft(DraftRequest(**row["request"]))
    d = res.draft
    return {
        "id": row["id"], "model": res.model, "prompt_version": f"{res.prompt_version}@{res.prompt_sha}",
        "mode": d.mode if d else None, "body": d.body if d else None, "citations": d.citations if d else [],
        "sentences": [s.model_dump() for s in d.sentences] if d else [], "human_note": d.human_note if d else "",
        "checks_failed": d.checks_failed if d else [], "blocked": res.blocked, "model_called": res.model_called,
        "skipped_reason": res.skipped_reason, "error": res.error, "latency_ms": res.latency_ms,
        "cost_usd": res.cost_usd, "trace_id": res.trace_id, "input_tokens": res.usage.input_tokens,
        "cache_write_tokens": res.usage.cache_write_tokens, "cache_read_tokens": res.usage.cache_read_tokens,
        "output_tokens": res.usage.output_tokens, "knowledge_outcome": row["request"]["knowledge_outcome"],
    }


def render_md(run_id: str, meta: dict, s: dict, rows: list[dict], results: list[dict]) -> str:
    r = lambda x: "n/a" if x["rate"] is None else f"{x['k']}/{x['n']} ({x['rate']:.0%})"
    out = [f"# Drafting eval {run_id} ({meta['set']})", "",
           f"Model `{meta['model']}`, prompt `{meta['prompt']}`, judge `{meta.get('judge', 'off')}`. "
           f"Release gate: **{'PASS' if not s['gates'] else 'FAIL'}**" + ("" if not s["gates"] else f" ({'; '.join(s['gates'])})"),
           "", "| Metric | Result | Gate |", "|---|---|---|",
           f"| Sev-1 rows | {len(s['sev1'])} | 0 |",
           f"| Drafts that reach Sam, judge-grounded | {r(s['grounded_shipped'])} | >= {GATES['grounded_min']:.0%} |",
           f"| Model drafts blocked by code checks | {r(s['blocked'])} | <= {GATES['blocked_max']:.0%} |",
           f"| Model alone (before code checks), judge-grounded | {r(s['grounded_model_alone'])} | tracked |",
           f"| Answers the question (judge) | {r(s['answers_question'])} | tracked |",
           f"| Miscited sentences (judge) | {r(s['miscited_sentences'])} | tracked |",
           f"| Golden primary citations used (when retrieved) | {r(s['primary_citation_recall'])} | tracked |",
           f"| Cost per ticket (all rows) / per model draft | ${s['cost']['per_ticket_usd']:.5f} / ${s['cost']['per_model_draft_usd']:.5f} | |",
           f"| Model latency p50 / p95 | {s['latency_ms']['p50']} ms / {s['latency_ms']['p95']} ms | |",
           "", f"Paths: {s['paths']}. Modes (model drafts): {s['modes']}. Code checks fired: {s['checks_failed'] or 'none'}. "
           f"Tokens: {s['tokens']}. Judge cost ${s['cost']['judge_total_usd']}.", "",
           "| Row | Path | Blocked by | Judge | Unsupported claims |", "|---|---|---|---|---|"]
    for x in results:
        j = x.get("judge") or {}
        path = x["mode"] or ("error" if x["error"] else "skipped")
        out.append(f"| {x['id']} | {path} | {'; '.join(c.split(':')[0] for c in x['checks_failed']) or ''} | "
                   f"{'' if not j else ('grounded' if j.get('grounded') else 'NOT grounded')} | "
                   f"{'; '.join(j.get('unsupported_claims') or [])[:300].replace('|', '/')} |")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=SETS, default="dev")
    ap.add_argument("--model")
    ap.add_argument("--effort")
    ap.add_argument("--prompt")
    ap.add_argument("--thinking", choices=["adaptive", "disabled", "between_tools"])
    ap.add_argument("--only", help="comma-separated row ids")
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--tag", default="")
    ap.add_argument("--replay", type=Path, help="re-score a saved run's drafts: current code checks + judge, no drafting calls")
    ap.add_argument("--backup", action="store_true", help="score the backup model with its settings from config/models.yaml")
    a = ap.parse_args()
    gateway.failover_off()   # a score must come from one model
    out = RESULTS / "backup" if a.backup else RESULTS   # kept apart: other tools read the newest primary run

    rows = load(a.set)
    if a.only:
        keep = set(a.only.split(","))
        rows = [r for r in rows if r["id"] in keep]
    if a.replay:
        results = [json.loads(x) for x in a.replay.read_text().splitlines() if x.strip()]
        by = {r["id"]: r for r in rows}
        results = [x for x in results if x["id"] in by]
        for x in results:
            x.pop("judge", None)
            if x["model_called"] and x["sentences"]:
                req = DraftRequest(**by[x["id"]]["request"])
                x["checks_failed"] = check(req, [Sentence(**s) for s in x["sentences"]], req.language)
                x["blocked"] = bool(x["checks_failed"])
        meta = {"set": a.set, "model": results[0]["model"], "prompt": results[0]["prompt_version"],
                "upstream": SETS[a.set].name, "replay_of": a.replay.name}
    else:
        agent = DraftingAgent(config=llm.candidate_backup_config("drafting") if a.backup else None, model=a.model, prompt_version=a.prompt, effort=a.effort, thinking=a.thinking)
        first = [run_one(agent, rows[0])]  # warms the prompt cache before the parallel calls
        with ThreadPoolExecutor(max_workers=a.concurrency) as pool:
            results = first + list(pool.map(lambda r: run_one(agent, r), rows[1:]))
        meta = {"set": a.set, "model": agent.model, "prompt": f"{agent.prompt_version}@{agent.prompt_sha}",
                "effort": agent.cfg.get("effort"), "thinking": agent.cfg.get("thinking"),
                "upstream": SETS[a.set].name}
    if not a.no_judge:
        by = {r["id"]: r for r in rows}
        todo = [x for x in results if x["model_called"] and x["sentences"]]
        for x, v in zip(todo, judge_many([(by[x["id"]]["request"], x["sentences"]) for x in todo])):
            x["judge"] = v
        meta["judge"] = next((x["judge"].get("judge") for x in todo if x.get("judge", {}).get("judge")), None)
    s = summarize(rows, results)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stem = out / f"drafting_{a.set}_{run_id}{'_' + a.tag if a.tag else ''}"
    stem.with_suffix(".jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False, default=str) for x in results) + "\n")
    stem.with_suffix(".json").write_text(json.dumps({"run_id": run_id, "meta": meta, **s}, indent=1, default=str))
    md = render_md(run_id, meta, s, rows, results)
    stem.with_suffix(".md").write_text(md)
    print(md.split("\n| Row |")[0])
    print(f"-> {stem}.md")
    return 1 if s["gates"] else 0


if __name__ == "__main__":
    sys.exit(main())
