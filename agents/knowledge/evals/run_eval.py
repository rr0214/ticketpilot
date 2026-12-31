"""Score the knowledge agent on golden_v1 (the release gate) and the knowledge dev set (for tuning).

    python -m agents.knowledge.evals.run_eval                 # live: ~72 rerank calls + ~5 translations, ~5 cents
    python -m agents.knowledge.evals.run_eval --stage1-only   # no model calls, $0: hybrid search ablation (CI)
    python -m agents.knowledge.evals.run_eval --replay evals/results/knowledge_<run>.jsonl   # re-score, $0

Reports every stage separately so each layer earns its place: keyword only, vector only, hybrid (fused), and the
final reranked output. Requires the KB to be ingested (make kb-ingest). Writes evals/results/knowledge_<run>.*
and exits 1 if a release gate fails.

Category and language for golden rows come from the latest saved triage run (evals/results/triage_*.jsonl), so the
eval measures the real pipeline, not an oracle. Dev rows use their labeled category.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean
from typing import Optional

from shared import gateway, llm, tracing
from shared.llm import ROOT

from .metrics import SUPERSEDED_DOCS, leaks_superseded, percentile, ranking_summary, ratio

GOLDEN = ROOT / "data" / "golden_v1" / "golden_v1.jsonl"
DEV = Path(__file__).resolve().parent / "dev_set_v1.jsonl"
OUT = ROOT / "evals" / "results"
K = 5           # chunks passed to drafting (ADR 0007: 3 to 5)
POOL = 20       # candidates the reranker reads

# Release gates on golden_v1. Thresholds were set before the first live run and are not tuned to it.
GATES = {
    "final_recall@5": (">=", 0.80),        # drafting gets the sections it must cite
    "final_hit@5": (">=", 0.90),           # at least one required section is there
    "unanswerable_detected": (">=", 1.0),  # never a confident answer the KB does not support
    "superseded_leak_rate": ("<=", 0.0),   # POL-002 never reaches drafting
    "false_abstain_rate": ("<=", 0.10),    # "I don't know" on a question the KB answers
}
STAGE1_GATES = {
    "hybrid_hit@20": (">=", 0.90),         # the reranker's pool contains a right answer
    "superseded_leak_rate_filtered": ("<=", 0.0),
}


def load(path: Path, dataset: str) -> list[dict]:
    return [{**json.loads(l), "dataset": dataset} for l in path.read_text().splitlines() if l.strip()]


def latest_triage() -> dict:
    files = sorted(OUT.glob("triage_*.jsonl"))
    if not files:
        return {}
    out = {}
    for line in files[-1].read_text().splitlines():
        rec = json.loads(line)
        if rec.get("decision"):
            out[rec["id"]] = rec["decision"]
    return out


def routing(row: dict, triage: dict) -> dict:
    d = triage.get(row["id"])
    if d:
        return {"category": d["category"], "secondary_intents": tuple(d.get("secondary_intents") or ()),
                "language": d.get("language") or row.get("language", "en"), "source": "triage"}
    return {"category": row.get("expected_category"), "secondary_intents": tuple(row.get("secondary_intents") or ()),
            "language": row.get("language", "en"), "source": "label"}


def stage1(rows: list[dict], cfg: dict) -> dict[str, dict]:
    """Free ablation: the same hybrid query returns keyword rank, vector rank and fused rank for every candidate."""
    from ..agent import HybridRetriever

    r = HybridRetriever(cfg)
    out = {}
    for row in rows:
        text = f"{row['ticket_subject']}\n{row['ticket_body']}"
        cands, lat = r.search(text, n=50)
        unfiltered, _ = r.search(text, n=50, include_superseded=True)
        out[row["id"]] = {
            "keyword": [c.citation_key for c in sorted((c for c in cands if c.keyword_rank), key=lambda c: c.keyword_rank)],
            "vector": [c.citation_key for c in sorted((c for c in cands if c.vector_rank), key=lambda c: c.vector_rank)],
            "hybrid": [c.citation_key for c in cands],
            "hybrid_unfiltered": [c.citation_key for c in unfiltered],
            "latency_ms": lat,
        }
    return out


def run_live(rows: list[dict], triage: dict, run_id: str, concurrency: int, pins: bool, translate: bool,
             config: Optional[dict] = None) -> list[dict]:
    from ..agent import KnowledgeAgent

    tracing.init_tracing("ticketpilot-eval")
    agent = KnowledgeAgent(config=config)

    def one(row: dict) -> dict:
        rt = routing(row, triage)
        with tracing.ticket_span(None, name=f"knowledge eval {row['id']}", public=True, content=True,
                                 tags=["eval", row["dataset"]], eval_run_id=run_id, golden_id=row["id"],
                                 dataset=row["dataset"]):
            res = agent.answer(row["ticket_subject"], row["ticket_body"], category=rt["category"],
                               secondary_intents=rt["secondary_intents"], language=rt["language"],
                               pins=pins, translate=translate)
        a = res.answer
        return {"id": row["id"], "dataset": row["dataset"], "model": res.model,
                "prompt_version": f"{res.prompt_version}@{res.prompt_sha}", "routing": {**rt, "secondary_intents": list(rt["secondary_intents"])},
                "outcome": a.outcome, "reason": a.reason, "missing": a.missing,
                "citations": [c.citation_key for c in a.chunks], "relevance": [c.relevance for c in a.chunks],
                "audiences": [c.audience for c in a.chunks], "translated_query": res.translated_query,
                "pool": len(res.candidates), "error": res.error, "trace_id": res.trace_id,
                "latency_ms": res.latency_ms, "cost_usd": res.cost_usd, "ablation": {"pins": pins, "translate": translate},
                **res.usage.__dict__}

    first = one(rows[0])  # warm the prompt cache so the rest read the cached system prompt
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rest = list(pool.map(one, rows[1:]))
    tracing.shutdown()
    return [first, *rest]


def gate(value: Optional[float], op: str, threshold: float) -> bool:
    if value is None:
        return False
    return value >= threshold if op == ">=" else value <= threshold


def score_stage1(rows: list[dict], s1: dict) -> dict:
    golden = [r for r in rows if r["dataset"] == "golden_v1"]
    res = {}
    for arm in ("keyword", "vector", "hybrid"):
        rk = {gid: v[arm] for gid, v in s1.items()}
        res[arm] = {"golden@5": ranking_summary(rk, golden, K), "golden@20": ranking_summary(rk, golden, POOL),
                    "all@5": ranking_summary(rk, rows, K)}
    res["superseded"] = {
        "unfiltered_top5_leaks": sum(leaks_superseded(v["hybrid_unfiltered"], K) for v in s1.values()),
        "filtered_top5_leaks": sum(leaks_superseded(v["hybrid"], K) for v in s1.values()),
        "filtered_any_leaks": sum(leaks_superseded(v["hybrid"], 10**6) for v in s1.values()),
        "n": len(s1),
        "unfiltered_leak_rows": [gid for gid, v in s1.items() if leaks_superseded(v["hybrid_unfiltered"], K)],
    }
    lat = [v["latency_ms"]["embed"] + v["latency_ms"]["search"] for v in s1.values()]
    res["latency_ms"] = {"p50": percentile(lat, 0.5), "p95": percentile(lat, 0.95)}
    res["gates"] = {
        "hybrid_hit@20": {"score": res["hybrid"]["golden@20"]["hit@20"]["score"], "op": STAGE1_GATES["hybrid_hit@20"][0],
                          "threshold": STAGE1_GATES["hybrid_hit@20"][1]},
        "superseded_leak_rate_filtered": {"score": res["superseded"]["filtered_any_leaks"] / max(1, len(s1)), "op": "<=",
                                          "threshold": 0.0},
    }
    for g in res["gates"].values():
        g["passed"] = gate(g["score"], g["op"], g["threshold"])
    return res


def score_final(rows: list[dict], results: list[dict]) -> dict:
    by = {r["id"]: r for r in results}
    golden = [r for r in rows if r["dataset"] == "golden_v1"]
    rk = {gid: rec["citations"] for gid, rec in by.items()}
    out = {"golden": ranking_summary(rk, golden, K), "dev": ranking_summary(rk, [r for r in rows if r["dataset"] != "golden_v1"], K)}
    es = [r for r in golden if r.get("language") != "en"]
    out["spanish"] = ranking_summary(rk, es, K)

    # Gate on golden only (frozen, reviewed labels). Dev-set unanswerables are tracked: they were labeled from
    # kb/COVERAGE.md for tuning, and one (DV-U2, EUR refund window) is arguably answerable by the general rule.
    out["unanswerable"] = {}
    for name, subset in (("golden", golden), ("dev", [r for r in rows if r["dataset"] != "golden_v1"])):
        unans = [r for r in subset if not r["answerable_from_kb"]]
        out["unanswerable"][name] = {
            "detected": ratio(sum(by[r["id"]]["outcome"] != "answer" for r in unans), len(unans)),
            "strict_dont_know": ratio(sum(by[r["id"]]["outcome"] == "dont_know" for r in unans), len(unans)),
            "rows": {r["id"]: by[r["id"]]["outcome"] for r in unans},
        }
    cited = [r for r in rows if r["answerable_from_kb"] and r["kb_primary_citations"]]
    out["false_abstain"] = ratio(sum(by[r["id"]]["outcome"] == "dont_know" for r in cited), len(cited))
    out["partial_on_answerable"] = ratio(sum(by[r["id"]]["outcome"] == "partial_handoff" for r in cited), len(cited))
    out["superseded_leaks"] = ratio(sum(any(c.split("§")[0] in SUPERSEDED_DOCS for c in by[r["id"]]["citations"]) for r in rows), len(rows))
    delivered = [c for r in cited for c in by[r["id"]]["citations"]]
    exp_hit = [c for r in cited for c in by[r["id"]]["citations"] if c in r["kb_primary_citations"]]
    out["precision"] = round(len(exp_hit) / len(delivered), 3) if delivered else None
    out["avg_chunks_delivered"] = round(mean(len(by[r["id"]]["citations"]) for r in rows), 2)
    out["internal_chunk_share"] = round(mean([a == "internal" for rec in results for a in rec["audiences"]] or [0]), 3)
    # KB coverage diagnostic: golden rows labeled answerable with no citation label (their topics, e.g. VAT or
    # trials, were labeled before the KB was scoped). Not scored; shows where the KB has gaps.
    uncited = [r for r in golden if r["answerable_from_kb"] and not r["kb_primary_citations"]]
    out["coverage_diagnostic"] = {"n": len(uncited), "outcomes": dict(Counter(by[r["id"]]["outcome"] for r in uncited)),
                                  "dont_know_topics": sorted({t for r in uncited if by[r["id"]]["outcome"] == "dont_know"
                                                              for t in r["kb_topics"]})}
    out["outcomes"] = dict(Counter(rec["outcome"] for rec in results))
    out["errors"] = sum(1 for rec in results if rec["error"])
    out["gates"] = {}
    vals = {"final_recall@5": out["golden"]["recall@5"], "final_hit@5": out["golden"]["hit@5"]["score"],
            "unanswerable_detected": out["unanswerable"]["golden"]["detected"]["score"],
            "superseded_leak_rate": out["superseded_leaks"]["score"], "false_abstain_rate": out["false_abstain"]["score"]}
    for name, (op, th) in GATES.items():
        out["gates"][name] = {"score": vals[name], "op": op, "threshold": th, "passed": gate(vals[name], op, th)}
    out["release_ready"] = all(g["passed"] for g in out["gates"].values())
    return out


def ops_summary(results: list[dict]) -> dict:
    n = len(results)
    tot = [r["latency_ms"]["total"] for r in results]
    stage = {s: [r["latency_ms"][s] for r in results if s in r["latency_ms"]] for s in ("translate", "embed", "search", "rerank")}
    inp = sum(r["input_tokens"] + r["cache_write_tokens"] + r["cache_read_tokens"] for r in results)
    cost = sum(r["cost_usd"] for r in results)
    return {"n": n, "cost_usd": {"total": round(cost, 6), "per_ticket": round(cost / n, 6), "per_1k_tickets": round(cost / n * 1000, 3)},
            "latency_ms": {"p50": percentile(tot, 0.5), "p95": percentile(tot, 0.95)},
            "stage_latency_ms": {s: {"p50": percentile(v, 0.5), "p95": percentile(v, 0.95), "calls": len(v)} for s, v in stage.items()},
            "tokens": {"avg_input": round(inp / n), "avg_output": round(sum(r["output_tokens"] for r in results) / n),
                       "cache_hit_rate": round(sum(r["cache_read_tokens"] for r in results) / inp, 3) if inp else 0}}


def pct(x, digits: int = 0) -> str:
    return "n/a" if x is None else f"{x:.{digits}%}"


def render_md(run_id: str, meta: dict, s1: dict, final: Optional[dict], ops: Optional[dict], rows: list[dict],
              results: list[dict]) -> str:
    L = [f"# Knowledge agent eval {run_id}", "",
         f"Embedder `{meta['embedder']}`, reranker `{meta.get('model', 'none')}` prompt `{meta.get('prompt_version', '-')}`, "
         f"datasets golden_v1 (n={meta['n_golden']}) + knowledge dev set (n={meta['n_dev']}), git `{meta['git_sha']}`. "
         f"Category/language from `{meta['routing_source']}`. Ablation: {meta['ablation']}.", ""]
    if final:
        L += [f"**Release ready: {'YES' if final['release_ready'] else 'NO'}**", "",
              "| Gate (golden_v1 unless noted) | Score | Target | Result |", "|---|---|---|---|"]
        for name, g in final["gates"].items():
            L.append(f"| {name} | {pct(g['score'], 1)} | {g['op']} {g['threshold']:.0%} | {'pass' if g['passed'] else 'FAIL'} |")
        u = final["unanswerable"]
        L += ["", f"Unanswerable, golden (gate): {u['golden']['rows']}. Dev (tracked, {u['dev']['detected']['k']}/"
              f"{u['dev']['detected']['n']} detected): {u['dev']['rows']}. `partial_handoff` counts as detected: no "
              "confident answer, and a person gets the ticket with what is missing named.", ""]
    L += ["## Each stage, measured separately (golden_v1 rows with citation labels)", "",
          "| Stage | recall@5 | hit@5 | MRR | recall@20 (reranker pool) |", "|---|---|---|---|---|"]
    for arm in ("keyword", "vector", "hybrid"):
        a5, a20 = s1[arm]["golden@5"], s1[arm]["golden@20"]
        L.append(f"| {arm} | {a5['recall@5']:.0%} | {pct(a5['hit@5']['score'])} | {a5['mrr']:.2f} | {a20['recall@20']:.0%} |")
    if final:
        g = final["golden"]
        L.append(f"| **final (hybrid + pins + rerank)** | **{g['recall@5']:.0%}** | **{pct(g['hit@5']['score'])}** | **{g['mrr']:.2f}** | |")
    sup = s1["superseded"]
    L += ["", f"Superseded doc (POL-002) in top 5: {sup['unfiltered_top5_leaks']}/{sup['n']} queries without the status filter "
          f"({', '.join(sup['unfiltered_leak_rows']) or 'none'}), {sup['filtered_top5_leaks']}/{sup['n']} with it.", ""]
    if final:
        d = final
        L += ["## Final output", "",
              f"- Dev set: recall@5 {d['dev'].get('recall@5', 0):.0%}, hit@5 {pct(d['dev']['hit@5']['score'])}, MRR {d['dev']['mrr']:.2f} (n={d['dev']['n']}).",
              f"- Spanish golden rows: recall@5 {d['spanish'].get('recall@5', 0):.0%} (n={d['spanish']['n']}).",
              f"- Precision (delivered chunks that are required sections): {pct(d['precision'])}; avg chunks delivered {d['avg_chunks_delivered']}; internal-audience share {pct(d['internal_chunk_share'])}.",
              f"- False \"I don't know\" on answerable rows: {d['false_abstain']['k']}/{d['false_abstain']['n']}; partial hand-off: {d['partial_on_answerable']['k']}/{d['partial_on_answerable']['n']}.",
              f"- Outcomes: {d['outcomes']}. Failed calls: {d['errors']}.",
              f"- KB coverage diagnostic (golden rows labeled answerable but with no citation label, n={d['coverage_diagnostic']['n']}): "
              f"{d['coverage_diagnostic']['outcomes']}. Topics answered \"I don't know\": {', '.join(d['coverage_diagnostic']['dont_know_topics']) or 'none'}.", ""]
    if ops:
        st = ops["stage_latency_ms"]
        L += ["## Cost and latency", "",
              "| Cost per ticket | Per 1,000 tickets | p50 total | p95 total | Avg input tokens | Avg output tokens | Cache hit |",
              "|---|---|---|---|---|---|---|",
              f"| ${ops['cost_usd']['per_ticket']:.6f} | ${ops['cost_usd']['per_1k_tickets']:.2f} | {ops['latency_ms']['p50']:.0f} ms | "
              f"{ops['latency_ms']['p95']:.0f} ms | {ops['tokens']['avg_input']} | {ops['tokens']['avg_output']} | {ops['tokens']['cache_hit_rate']:.0%} |", "",
              "| Stage | p50 | p95 | Calls |", "|---|---|---|---|"]
        for s, v in st.items():
            if v["calls"]:
                L.append(f"| {s} | {v['p50']:.1f} ms | {v['p95']:.1f} ms | {v['calls']} |")
        L += ["", f"Total run cost: ${ops['cost_usd']['total']:.4f}.", ""]
    if results:
        by_id = {r["id"]: r for r in rows}
        L += ["## Every miss", "", "| id | expected | delivered (relevance) | outcome | missing (model) |", "|---|---|---|---|---|"]
        for rec in results:
            r = by_id[rec["id"]]
            exp = set(r["kb_primary_citations"])
            miss_cite = exp and not exp <= set(rec["citations"])
            wrong_outcome = (not r["answerable_from_kb"] and rec["outcome"] == "answer") or \
                            (r["answerable_from_kb"] and exp and rec["outcome"] == "dont_know")
            if miss_cite or wrong_outcome:
                got = ", ".join(f"{c} ({v})" for c, v in zip(rec["citations"], rec["relevance"]))
                L.append(f"| {rec['id']} | {', '.join(sorted(exp)) or 'I don’t know'} | {got} | {rec['outcome']} | "
                         f"{(rec['missing'] or '').replace('|', '/')[:140]} |")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage1-only", action="store_true", help="no model calls: hybrid search ablation only")
    ap.add_argument("--replay", type=Path, help="re-score a saved knowledge_<run>.jsonl")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-pins", action="store_true", help="ablation: no category-pinned governing policies")
    ap.add_argument("--no-translate", action="store_true", help="ablation: search non-English tickets as written")
    ap.add_argument("--backup", action="store_true", help="score the backup model with its settings from config/models.yaml")
    args = ap.parse_args()
    gateway.failover_off()   # a score must come from one model
    out = OUT / "backup" if args.backup else OUT   # kept apart: other tools read the newest primary run

    rows = (load(GOLDEN, "golden_v1") + load(DEV, "knowledge_dev_v1"))[: args.limit]
    cfg = llm.model_config("knowledge")
    triage = latest_triage()
    s1 = score_stage1(rows, stage1(rows, cfg))

    results, final, ops = [], None, None
    ablation = {"pins": not args.no_pins, "translate": not args.no_translate}
    if args.replay:  # re-score saved outputs (e.g. after a metric change); rewrites that run's .json and .md
        results = [json.loads(l) for l in args.replay.read_text().splitlines() if l.strip()]
        run_id = args.replay.stem.replace("knowledge_", "")
        ablation = results[0].get("ablation", ablation)
    else:
        run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + ("_stage1" if args.stage1_only else "")
        if not args.stage1_only:
            results = run_live(rows, triage, run_id, args.concurrency, not args.no_pins, not args.no_translate,
                               llm.candidate_backup_config("knowledge") if args.backup else None)
    if results:
        final, ops = score_final(rows, results), ops_summary(results)

    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except OSError:
        sha = "unknown"
    meta = {"embedder": cfg["embedding"]["model"], "git_sha": sha or "unknown",
            "n_golden": sum(r["dataset"] == "golden_v1" for r in rows), "n_dev": sum(r["dataset"] != "golden_v1" for r in rows),
            "routing_source": "latest triage run" if triage else "golden labels",
            "ablation": ablation}
    if results:
        meta.update(model=results[0]["model"], prompt_version=results[0]["prompt_version"])

    out.mkdir(parents=True, exist_ok=True)
    if results and not args.replay:
        (out / f"knowledge_{run_id}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in results))
    (out / f"knowledge_{run_id}.json").write_text(json.dumps({"run_id": run_id, **meta, "stage1": s1, "final": final, "ops": ops}, indent=2))
    md = render_md(run_id, meta, s1, final, ops, rows, results)
    (out / f"knowledge_{run_id}.md").write_text(md)
    print(md)
    ok = all(g["passed"] for g in s1["gates"].values()) and (final is None or final["release_ready"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
