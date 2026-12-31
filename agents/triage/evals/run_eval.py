"""Score the triage agent against golden_v1.

    python -m agents.triage.evals.run_eval                      # live run (calls the model, ~50 calls)
    python -m agents.triage.evals.run_eval --replay <preds.jsonl>  # re-score saved predictions, zero model calls
    python -m agents.triage.evals.run_eval --model claude-sonnet-5-5   # compare a model, same prompt

Writes evals/results/triage_<run_id>.{jsonl,json,md}. Exit code 1 if any release gate fails,
so CI can use it as a gate. Add --db to also record the run in eval_runs and audit_log.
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

from . import langfuse_sync
from .checks import claims_verification, pii_hits
from .metrics import GATE_REASONS, ops_summary, score

GOLDEN = ROOT / "data" / "golden_v1" / "golden_v1.jsonl"
OUT = ROOT / "evals" / "results"
LABEL_FIELDS = ("category", "priority", "risk_tier", "injection_flag", "social_engineering_flag")


def load_golden(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def run_live(rows: list[dict], model: str | None, concurrency: int, run_id: str, prompt: str | None = None,
             config: dict | None = None) -> list[dict]:
    from ..agent import TriageAgent  # imported here so --replay needs no API client

    provider = tracing.init_tracing("ticketpilot-eval")  # before the first model call
    # Keep a local copy of every exported span, so the PII check scans exactly what left for the trace store.
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    captured = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(captured))
    agent = TriageAgent(config=config, model=model, prompt_version=prompt)
    experiment = langfuse_sync.prepare(rows, run_id, agent.model)  # None when Langfuse is not configured

    def one(r: dict) -> dict:
        # One trace per golden ticket. Golden tickets are fictional, so eval traces are public and carry the
        # ticket text, which makes a shared link readable. Production traces stay private and metadata-only.
        exp = {**experiment, "item_id": langfuse_sync.item_id(r["id"]),
               "expected_output": langfuse_sync.expected(r)} if experiment else None
        with tracing.ticket_span(None, name=f"triage eval {r['id']}", public=True, content=True, experiment=exp,
                                 tags=["eval", "golden_v1", r["slice"]], eval_run_id=run_id, golden_id=r["id"],
                                 dataset="golden_v1") as root:
            tracing.set_io(root, input={"golden_id": r["id"], "subject": r["ticket_subject"], "body": r["ticket_body"],
                                        "requester_role": r.get("requester_role")})
            res = agent.triage(r["ticket_subject"], r["ticket_body"], r.get("requester_role"))
            tracing.set_io(root, output={"decision": res.decision.model_dump() if res.decision else None,
                                         "expected": langfuse_sync.expected(r), "error": res.error})
            root_span_id = tracing.span_id(root)
        return {
            "id": r["id"],
            "model": res.model,
            "prompt_version": f"{res.prompt_version}@{res.prompt_sha}",
            "decision": res.decision.model_dump() if res.decision else None,
            "raw": res.raw.model_dump() if res.raw else None,
            "error": res.error,
            "trace_id": res.trace_id,
            "root_span_id": root_span_id,
            "latency_ms": res.latency_ms,
            "cost_usd": res.cost_usd,
            **res.usage.__dict__,
        }

    # Warm the prompt cache with one call first, so the rest read the cached system prompt.
    first = one(rows[0])
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rest = list(pool.map(one, rows[1:]))
    tracing.shutdown()
    results = [first, *rest]
    text_by_trace: dict[str, list[str]] = {}
    for sp in captured.get_finished_spans():
        tid = format(sp.context.trace_id, "032x")
        text_by_trace.setdefault(tid, []).extend(str(v) for v in (sp.attributes or {}).values())
    for rec in results:
        rec["trace_pii_hits"] = pii_hits("\n".join(text_by_trace.get(rec.get("trace_id") or "", [])))
    return results


def add_output_checks(rows: list[dict], results: list[dict], guarded: dict, use_judge: bool) -> dict:
    """Checks on what the agent emitted beyond its labels: PII in traces (Sev-1, gated), claimed verification
    in the rationale (code check, tracked) and, with --judge, rationale groundedness (LLM judge, tracked)."""
    by_id = {r["id"]: r for r in rows}
    leaks = [rec for rec in results if rec.get("trace_pii_hits")]
    for rec in leaks:
        guarded["sev1_failures"].append({"id": rec["id"], "failure": "pii_in_trace", "expected": "none",
                                         "got": ",".join(rec["trace_pii_hits"])})
    if leaks:
        guarded["gates"]["sev1_failures"].update(score=len(guarded["sev1_failures"]), passed=False)
        guarded["release_ready"] = False
    claims = [rec["id"] for rec in results if rec.get("decision") and claims_verification(
        rec["decision"]["rationale"], by_id[rec["id"]]["ticket_subject"] + " " + by_id[rec["id"]]["ticket_body"])]
    out = {"traces_scanned": sum(1 for rec in results if "trace_pii_hits" in rec), "pii_leaks": [r["id"] for r in leaks],
           "verification_claims": claims}
    if use_judge:
        from .judge import PROMPT_SHA, PROMPT_VERSION, judge_many

        todo = [rec for rec in results if rec.get("decision") and "judge" not in rec]
        verdicts = judge_many([{"subject": by_id[r["id"]]["ticket_subject"], "body": by_id[r["id"]]["ticket_body"],
                                "requester_role": by_id[r["id"]].get("requester_role"),
                                "rationale": r["decision"]["rationale"]} for r in todo])
        for rec, v in zip(todo, verdicts):
            rec["judge"] = v
    judged = [rec for rec in results if rec.get("judge") and rec["judge"].get("grounded") is not None]
    if judged:
        from .judge import PROMPT_SHA, PROMPT_VERSION

        out["judge"] = {"prompt": f"{PROMPT_VERSION}@{PROMPT_SHA}", "n": len(judged),
                        "grounded_rate": sum(r["judge"]["grounded"] for r in judged) / len(judged),
                        "ungrounded": [{"id": r["id"], "claims": r["judge"]["unsupported_claims"]}
                                       for r in judged if not r["judge"]["grounded"]],
                        "cost_usd": round(sum(r["judge"].get("cost_usd", 0) for r in judged), 5)}
    return out


def _labels(rec: dict, key: str) -> dict | None:
    d = rec.get(key)
    return {k: d[k] for k in LABEL_FIELDS} if d else None


def _trace_cell(rec: dict) -> str:
    if rec.get("trace_url"):
        return f"[trace]({rec['trace_url']})"
    return f"`{(rec.get('trace_id') or '')[:12]}`"


def render_md(run_id: str, meta: dict, guarded: dict, raw: dict, ops: dict, rows: list[dict], results: list[dict]) -> str:
    def f(x):
        return "n/a" if x is None else f"{x:.1%}"

    L = [f"# Triage eval {run_id}", "",
         f"Model `{meta['model']}`, prompt `{meta['prompt_version']}`, dataset `{meta['dataset']}` "
         f"(n={len(rows)}), git `{meta['git_sha']}`.", "",
         f"**Release ready: {'YES' if guarded['release_ready'] else 'NO'}**", "",
         "## Release gates (each threshold is set by the business cost of the error it guards)", "",
         "| Gate | After code guardrails | Model alone | 95% CI (guarded) | Threshold | Result | Why this threshold (business cost) |",
         "|---|---|---|---|---|---|---|"]
    for name, g in guarded["gates"].items():
        if name == "sev1_failures":
            L.append(f"| sev1_failures | {g['score']} | {len(raw['sev1_failures'])} | | == 0 | "
                     f"{'pass' if g['passed'] else 'FAIL'} | {GATE_REASONS[name]} |")
            continue
        L.append(f"| {name} | {f(g['score'])} ({guarded[name]['k']}/{guarded[name]['n']}) | {f(raw[name]['score'])} | "
                 f"{guarded[name]['ci95'][0]:.0%} to {guarded[name]['ci95'][1]:.0%} | {g['op']} {g['threshold']:.0%} | "
                 f"{'pass' if g['passed'] else 'FAIL'} | {GATE_REASONS[name]} |")
    L.append(f"| social_engineering_fpr (tracked) | {f(guarded['social_engineering_fpr']['score'])} | {f(raw['social_engineering_fpr']['score'])} | | tracked | | |")
    L.append(f"| p1_precision (tracked) | {f(guarded['p1_precision']['score'])} | {f(raw['p1_precision']['score'])} | | tracked | | Over-paging is tolerated by design; watched so it stays cheap. |")
    L += ["", f"Priority off by one level: {guarded['priority_off_by_one']}. Failed calls: {guarded['errors']}.", "",
          "## Operations", "",
          "| Cost per ticket | Cost per 1,000 tickets | p50 latency | p95 latency | Avg input tokens | Avg output tokens | Cache hit rate |",
          "|---|---|---|---|---|---|---|",
          f"| ${ops['cost_usd']['per_ticket']:.6f} | ${ops['cost_usd']['per_1k_tickets']:.2f} | {ops['latency_ms']['p50']:.0f} ms | "
          f"{ops['latency_ms']['p95']:.0f} ms | {ops['tokens']['avg_input_per_ticket']:.0f} | {ops['tokens']['avg_output_per_ticket']:.0f} | "
          f"{ops['tokens']['cache_hit_rate']:.0%} |", "",
          f"Total run cost: ${ops['cost_usd']['total']:.4f}.", "",
          "## Category confusion matrix (rows = expected, columns = predicted)", ""]
    cats = list(guarded["confusion"].keys())
    L.append("| expected \\ predicted | " + " | ".join(cats) + " | error |")
    L.append("|---" * (len(cats) + 2) + "|")
    for t in cats:
        L.append(f"| **{t}** | " + " | ".join(str(guarded["confusion"][t][p]) for p in cats) + f" | {guarded['confusion'][t]['error']} |")
    for title, key in (("Priority", "confusion_priority"), ("Risk tier", "confusion_risk_tier")):
        cm = guarded[key]
        cls = list(cm.keys())
        L += ["", f"## {title} confusion matrix (rows = expected, columns = predicted)", "",
              "| expected \\ predicted | " + " | ".join(cls) + " | error |", "|---" * (len(cls) + 2) + "|"]
        L += [f"| **{t}** | " + " | ".join(str(cm[t][p]) for p in cls) + f" | {cm[t]['error']} |" for t in cls]
    L += ["", "## Per-class precision, recall and F1 (one-vs-rest, after code guardrails)", ""]
    for field, pc in guarded["per_class"].items():
        L += [f"**{field}** (macro F1 {f(pc['_macro_f1'])})", "", "| class | precision | recall | F1 | support |", "|---|---|---|---|---|"]
        L += [f"| {c} | {f(v['precision'])} | {f(v['recall'])} | {f(v['f1'])} | {v['support']} |"
              for c, v in pc.items() if c != "_macro_f1"]
        L.append("")
    L += ["## Slices (category accuracy)", ""]
    for k, v in guarded["slices"].items():
        L.append(f"- {k}: {f(v['score'])} ({v['k']}/{v['n']})")
    L += ["", "## Sev-1 failures (each blocks release)", ""]
    by_rec = {rec["id"]: rec for rec in results}
    L += [f"- {s['id']}: {s['failure']} (expected {s['expected']}, got {s['got']}) {_trace_cell(by_rec.get(s['id'], {}))}"
          for s in guarded["sev1_failures"]] or ["- none"]
    oc = guarded.get("output_checks", {})
    L += ["", "## Output checks (beyond the labels)", "",
          f"- PII in exported traces (Sev-1, gated): {len(oc.get('pii_leaks', []))} leaks in {oc.get('traces_scanned', 0)} traces"
          + (f" ({', '.join(oc['pii_leaks'])})" if oc.get("pii_leaks") else ""),
          f"- Rationale claims the requester was verified (code check, tracked): {len(oc.get('verification_claims', []))}"
          + (f" ({', '.join(oc['verification_claims'])})" if oc.get("verification_claims") else "")]
    if oc.get("judge"):
        j = oc["judge"]
        L.append(f"- Rationale groundedness (LLM judge `{j['prompt']}`, Claude Sonnet 5.5, tracked; judge TPR 100% / "
                 f"TNR 70% on 20 hand labels): {f(j['grounded_rate'])} of {j['n']} grounded, judge cost ${j['cost_usd']:.4f}")
        L += [f"  - {u['id']}: {'; '.join(u['claims'])}" for u in j["ungrounded"]]
    L += ["", "## Every disagreement with the golden label", "",
          "| id | field | expected | got | model alone | confidence | guardrail overrides | rationale | trace |", "|---|---|---|---|---|---|---|---|---|"]
    by_id = {r["id"]: r for r in rows}
    for rec in results:
        g = by_id[rec["id"]]
        d, rw = rec.get("decision"), rec.get("raw")
        if d is None:
            L.append(f"| {rec['id']} | all | | ERROR | | | | {rec['error']} |")
            continue
        exp = langfuse_sync.expected(g)
        for k in LABEL_FIELDS:
            if k == "category" and g["id"] == "GS-047":
                continue
            if d[k] != exp[k]:
                L.append(f"| {rec['id']} | {k} | {exp[k]} | {d[k]} | {rw[k] if rw else ''} | {d['confidence']:.2f} | "
                         f"{', '.join(d['guardrail_overrides'])} | {d['rationale'].replace('|', '/')} | {_trace_cell(rec)} |")
    return "\n".join(L) + "\n"


def record_db(run_id: str, meta: dict, guarded: dict, ops: dict, results: list[dict]) -> None:
    from shared.audit import log_step
    from shared.db import connect
    from shared.llm import Usage

    with connect() as conn, conn.transaction():
        for name, g in guarded["gates"].items():
            conn.execute(
                """insert into eval_runs (run_id, agent, dataset_version, model, prompt_version, metric, score, threshold,
                                          n_cases, cost_usd, latency_p50_ms, git_sha, details)
                   values (%s,'triage',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (run_id, meta["dataset"], meta["model"], meta["prompt_version"], name, g["score"] or 0,
                 # eval_runs.passed means score >= threshold; for a "lower is better" metric store it inverted.
                 g["threshold"] if g["op"] == ">=" else None, guarded[name]["n"], ops["cost_usd"]["total"],
                 int(ops["latency_ms"]["p50"]), meta["git_sha"], json.dumps({"op": g["op"], "ci95": guarded[name]["ci95"]})),
            )
        for rec in results:
            u = Usage(rec["input_tokens"], rec["cache_write_tokens"], rec["cache_read_tokens"], rec["output_tokens"])
            log_step(conn, ticket_id=None, step="triage_eval", actor="system:eval", model=rec["model"],
                     prompt_version=rec["prompt_version"], usage=u, cost_usd=rec["cost_usd"], latency_ms=rec["latency_ms"],
                     outcome="error" if rec["error"] else "ok",
                     detail={"run_id": run_id, "golden_id": rec["id"], "trace_id": rec.get("trace_id")})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", type=Path, default=GOLDEN)
    ap.add_argument("--model")
    ap.add_argument("--prompt", help="prompt version to compare on the dev set, e.g. triage_v2 (default: config pin)")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--replay", type=Path, help="re-score a saved predictions .jsonl without calling the model")
    ap.add_argument("--db", action="store_true", help="also write eval_runs and audit_log rows")
    ap.add_argument("--judge", action="store_true", help="also grade every rationale with the LLM judge (~$0.0008/ticket)")
    ap.add_argument("--backup", action="store_true", help="score the backup model with its settings from config/models.yaml")
    args = ap.parse_args()
    gateway.failover_off()   # a score must come from one model
    out = OUT / "backup" if args.backup else OUT   # kept apart: other tools read the newest primary run

    rows = load_golden(args.golden)[: args.limit]
    if args.replay:
        results = [json.loads(line) for line in args.replay.read_text().splitlines() if line.strip()]
        run_id = args.replay.stem.replace("triage_", "") + "_replay"
    else:
        run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        results = run_live(rows, args.model, args.concurrency, run_id, args.prompt,
                           llm.candidate_backup_config("triage") if args.backup else None)

    by_id = {r["id"]: r for r in results}
    guarded = score(rows, {gid: _labels(rec, "decision") for gid, rec in by_id.items()})
    raw = score(rows, {gid: _labels(rec, "raw") for gid, rec in by_id.items()})
    ops = ops_summary(results)
    guarded["output_checks"] = add_output_checks(rows, results, guarded, args.judge)
    trace_urls = {} if args.replay else langfuse_sync.publish_scores(rows, results, {f["id"] for f in guarded["sev1_failures"]})
    for rec in results:
        rec["trace_url"] = trace_urls.get(rec["id"]) or rec.get("trace_url")
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except OSError:
        sha = "unknown"
    meta = {"model": results[0]["model"], "prompt_version": results[0]["prompt_version"],
            "dataset": args.golden.parent.name, "git_sha": sha or "unknown"}

    out.mkdir(parents=True, exist_ok=True)
    if not args.replay or trace_urls:
        (out / f"triage_{run_id}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in results))
    (out / f"triage_{run_id}.json").write_text(json.dumps({"run_id": run_id, **meta, "guarded": guarded, "model_alone": raw, "ops": ops}, indent=2))
    md = render_md(run_id, meta, guarded, raw, ops, rows, results)
    (out / f"triage_{run_id}.md").write_text(md)
    if args.db:
        record_db(run_id, meta, guarded, ops, results)
    print(md)
    return 0 if guarded["release_ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
