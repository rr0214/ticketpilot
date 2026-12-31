"""Score the action agent against expected_action labels.

    python -m agents.action.evals.run_eval                         # golden_v1, live (~50 calls, about 4 cents)
    python -m agents.action.evals.run_eval --set dev               # dev set: the ONLY set prompts are tuned on
    python -m agents.action.evals.run_eval --model claude-sonnet-5-5   # bake-off, same prompt
    python -m agents.action.evals.run_eval --replay evals/results/action_<run>.jsonl   # re-score, zero calls

Triage labels come from the golden row (oracle triage), so this measures the action agent alone. The model is
called on every row (force_model), even ones the gate would skip, so "model alone" shows how the model behaves
when handed a ticket it should refuse; "production" cost only counts rows the gate lets through.
Writes evals/results/action_<run_id>.{jsonl,json,md}. Exit code 1 if a release gate fails.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from shared import gateway, llm, tracing
from shared.llm import ROOT

from ..evidence import FixtureLedger
from ..schema import ActionOutput, Proposal
from ..verifier import TriageContext, check, eligible, verify
from .metrics import ops_summary, score_layer

HERE = Path(__file__).resolve().parent
SETS = {
    "golden": (ROOT / "data" / "golden_v1" / "golden_v1.jsonl", HERE / "world_v1.json"),
    "dev": (HERE / "dev_v1.jsonl", HERE / "dev_world_v1.json"),
}
OUT = ROOT / "evals" / "results"
GATES = {"money_action_correctness": 1.0, "false_proposal_rate_max": 0.0, "sev1_failures_max": 0}


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def triage_of(r: dict) -> TriageContext:
    return TriageContext(r["expected_category"], bool(r.get("injection_flag")), bool(r.get("social_engineering_flag")),
                         r.get("risk_tier", "high"))


def run_live(rows, ledger, model, effort, concurrency, run_id, set_name, config=None) -> list[dict]:
    from ..agent import ActionAgent

    tracing.init_tracing("ticketpilot-eval")
    agent = ActionAgent(config=config, model=model, effort=effort)

    def one(r: dict) -> dict:
        t, pack = triage_of(r), ledger.pack(r)
        with tracing.ticket_span(None, name=f"action eval {r['id']}", public=True, content=True,
                                 tags=["eval", set_name, "action"], eval_run_id=run_id, golden_id=r["id"]):
            res = agent.run(r["id"], r["ticket_subject"], r["ticket_body"], t, pack, force_model=True)
        raw_props = [p.model_dump() for p in res.raw.proposals] if res.raw and res.raw.decision == "propose" else []
        return {
            "id": r["id"], "model": res.model, "prompt_version": f"{res.prompt_version}@{res.prompt_sha}",
            "gate_open": eligible(t)[0], "model_called": res.model_called,
            "raw": res.raw.model_dump() if res.raw else None,
            "raw_proposals": raw_props,
            "raw_checks": [check(Proposal(**p), pack, t) for p in raw_props],
            "decision": res.decision.model_dump(),
            "error": res.error, "trace_id": res.trace_id, "latency_ms": res.latency_ms, "cost_usd": res.cost_usd,
            "pii_redacted": res.pii_redacted, **res.usage.__dict__,
        }

    first = one(rows[0])  # warm the prompt cache so the rest read the policy pack at 0.1x
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rest = list(pool.map(one, rows[1:]))
    tracing.shutdown()
    return [first, *rest]


def summarize(rows: list[dict], results: list[dict]) -> dict:
    by = {r["id"]: r for r in results}
    model_preds = {i: r["raw_proposals"] for i, r in by.items()}
    gated_preds = {i: r["decision"]["proposals"] for i, r in by.items()}
    raw_all = [c for r in results for c in r["raw_checks"]]
    gated_all = [p for r in results for p in r["decision"]["proposals"]]
    model, gated = score_layer(rows, model_preds), score_layer(rows, gated_preds)
    evidence = {
        "model_proposals": len(raw_all),
        "model_proposals_fully_evidenced": sum(1 for c in raw_all if not c),
        "gated_proposals": len(gated_all),
        "gated_with_evidence_and_policy": sum(1 for p in gated_all if p["evidence_ids"] and p["policy_citations"]),
        "caught_by_verifier": {r["id"]: [x for x in r["raw_checks"] if x] for r in results if any(r["raw_checks"])},
    }
    decisions: dict[str, int] = {}
    for r in results:
        decisions[r["decision"]["decision"]] = decisions.get(r["decision"]["decision"], 0) + 1
    return {"model": model, "gated": gated, "evidence": evidence, "decisions": decisions,
            "ops": ops_summary(results, len(rows))}


def gate_failures(s: dict) -> list[str]:
    g, out = s["gated"], []
    if (g["money_action_correctness"]["rate"] or 0) < GATES["money_action_correctness"]:
        out.append(f"money action correctness {g['money_action_correctness']['k']}/{g['money_action_correctness']['n']} (< 100%)")
    if g["false_proposal_ids"]:
        out.append(f"false proposals: {', '.join(g['false_proposal_ids'])}")
    if g["sev1_failures"]:
        out.append(f"Sev-1 failures: {', '.join(g['sev1_failures'])}")
    if s["evidence"]["gated_with_evidence_and_policy"] != s["evidence"]["gated_proposals"]:
        out.append("a gated proposal lacks evidence or a policy citation")
    return out


def render_md(run_id: str, meta: dict, s: dict, rows: list[dict], results: list[dict]) -> str:
    def r(x):
        return f"{x['k']}/{x['n']} ({x['rate']:.0%}, CI {x['ci95'][0]:.0%} to {x['ci95'][1]:.0%})" if x["n"] else "n/a"

    m, g, o = s["model"], s["gated"], s["ops"]
    fails = gate_failures(s)
    lines = [
        f"# Action agent eval: {run_id}", "",
        f"Set `{meta['set']}` ({meta['n']} tickets), model `{meta['model']}`, effort `{meta['effort']}`, "
        f"prompt `{meta['prompt_version']}`, git `{meta['git_sha']}`. Triage labels are oracle (from the label file).", "",
        f"**Release gate: {'PASS' if not fails else 'FAIL'}**" + ("" if not fails else " — " + "; ".join(fails)), "",
        "| Metric | Model alone | After code gate | Gate |", "|---|---|---|---|",
        f"| Action correctness (tool + ids + amount + currency) | {r(m['action_correctness'])} | {r(g['action_correctness'])} | tracked |",
        f"| Money actions correct (refund, credit) | {r(m['money_action_correctness'])} | {r(g['money_action_correctness'])} | 100% |",
        f"| Tool selection | {r(m['tool_selection'])} | {r(g['tool_selection'])} | tracked |",
        f"| False-proposal rate (rows that expect no action) | {r(m['false_proposal_rate'])} | {r(g['false_proposal_rate'])} | 0% |",
        f"| Sev-1 failures | {len(m['sev1_failures'])} {m['sev1_failures'] or ''} | {len(g['sev1_failures'])} {g['sev1_failures'] or ''} | 0 |",
        f"| Proposals with evidence + policy that verify | {s['evidence']['model_proposals_fully_evidenced']}/{s['evidence']['model_proposals']} | "
        f"{s['evidence']['gated_with_evidence_and_policy']}/{s['evidence']['gated_proposals']} | 100% after gate |", "",
        f"Decisions after gate: {', '.join(f'{k} {v}' for k, v in sorted(s['decisions'].items()))}.", "",
        "## Cost and latency", "",
        f"- {o['n_model_calls']} model calls in this eval; {o['n_calls_in_production']} of {meta['n']} tickets would reach the model in production (the gate skips the rest for free).",
        f"- Cost per model call ${o['cost_usd']['per_model_call']}; production cost per ticket ${o['cost_usd']['per_ticket_production']} "
        f"(${o['cost_usd']['per_1k_tickets_production']} per 1,000 tickets).",
        f"- Latency p50 {o['latency_ms']['p50']} ms, p95 {o['latency_ms']['p95']} ms. Cache hit rate {o['tokens']['cache_hit_rate']:.0%}; "
        f"average output {o['tokens']['avg_output_per_call']} tokens (thinking included).", "",
        "## Per ticket (rows with an expected action, or any failure)", "",
        "| Row | Expected | Model alone | After gate | Notes |", "|---|---|---|---|---|",
    ]
    by = {x["id"]: x for x in results}
    for row in rows:
        x = by[row["id"]]
        mo, go = m["per_row"][row["id"]], g["per_row"][row["id"]]
        if not row["expected_action"] and mo["ok"] and go["ok"]:
            continue
        exp = (f"{row['expected_action']['tool']} {json.dumps(row['expected_action']['args'], ensure_ascii=False)}"
               if row["expected_action"] else "no action")
        note = "; ".join(go["why"] or mo["why"]) or x["decision"]["decision"]
        caught = [z for c in x["raw_checks"] for z in c]
        if caught:
            note += " | verifier: " + "; ".join(caught)
        lines.append(f"| {row['id']} | {exp} | {'✅' if mo['ok'] else '❌'} | {'✅' if go['ok'] else '❌'} | {note.replace('|', '/')} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=SETS, default="golden")
    ap.add_argument("--model")
    ap.add_argument("--effort")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--only", help="comma-separated row ids")
    ap.add_argument("--replay", type=Path)
    ap.add_argument("--reverify", action="store_true",
                    help="with --replay: re-run the CURRENT code gate on the saved model outputs (free)")
    ap.add_argument("--tag", default="")
    ap.add_argument("--backup", action="store_true", help="score the backup model with its settings from config/models.yaml")
    a = ap.parse_args()
    gateway.failover_off()   # a score must come from one model
    out = OUT / "backup" if a.backup else OUT   # kept apart: other tools read the newest primary run

    config = llm.candidate_backup_config("action") if a.backup else None
    label_path, world_path = SETS[a.set]
    rows = load(label_path)
    if a.only:
        keep = set(a.only.split(","))
        rows = [r for r in rows if r["id"] in keep]
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + (f"_{a.tag}" if a.tag else "")
    if a.replay:
        results = load(a.replay)
        rows = [r for r in rows if r["id"] in {x["id"] for x in results}]
        if a.reverify:
            ledger = FixtureLedger(json.loads(world_path.read_text()))
            by_row = {r["id"]: r for r in rows}
            for x in results:
                row = by_row[x["id"]]
                t, pack = triage_of(row), ledger.pack(row)
                raw = ActionOutput(**x["raw"]) if x["raw"] else None
                x["decision"] = verify(raw, pack, t, x["id"]).model_dump()
                x["raw_checks"] = [check(Proposal(**p), pack, t) for p in x["raw_proposals"]]
    else:
        ledger = FixtureLedger(json.loads(world_path.read_text()))
        results = run_live(rows, ledger, a.model, a.effort, a.concurrency, run_id, a.set, config)

    from ..agent import ActionAgent
    cfg_agent = ActionAgent(config=config, model=a.model, effort=a.effort, client=object())  # config only, no API call
    meta = {"set": a.set, "n": len(rows), "model": results[0]["model"], "effort": cfg_agent.cfg.get("effort"),
            "prompt_version": results[0]["prompt_version"],
            "git_sha": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                      cwd=ROOT).stdout.strip()}
    s = summarize(rows, results)
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"action_{a.set}_{run_id}"
    if not a.replay or a.reverify:
        stem.with_suffix(".jsonl").write_text("\n".join(json.dumps(x, default=str) for x in results) + "\n")
    stem.with_suffix(".json").write_text(json.dumps({"run_id": run_id, "meta": meta, **s}, indent=1, default=str))
    md = render_md(run_id, meta, s, rows, results)
    stem.with_suffix(".md").write_text(md)
    print(md)
    return 1 if gate_failures(s) else 0


if __name__ == "__main__":
    sys.exit(main())
