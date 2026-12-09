"""Freeze the drafting eval's inputs: one DraftRequest per ticket, built from what the upstream agents
actually returned, so drafting is scored on realistic inputs without re-running (or paying for) them.

  golden_v1: triage = the golden labels (oracle, same as the action eval), knowledge = baseline run
             knowledge_20261208T173048Z (recall@5 93%), action = action_golden_20261208T174537Z_pol011_final.
  dev:       knowledge dev_set_v1 (22 rows, same knowledge run, no action) + action dev_v1 (12 rows; knowledge
             run live once here against the local DB, action = action_dev_20261208T174443Z_pol011).

Chunk text comes from kb/ (the same parser ingest uses), so a KB edit shows up in the next eval.
Run: python -m agents.drafting.evals.build_upstream [--live-knowledge]   (writes *_upstream_v1.jsonl here)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from agents.knowledge.ingest import load_kb
from agents.knowledge.schema import CitedChunk
from shared.llm import ROOT

HERE = Path(__file__).resolve().parent
RESULTS = ROOT / "evals" / "results"
KNOWLEDGE_RUN = RESULTS / "knowledge_20261208T173048Z.jsonl"
ACTION_GOLDEN = RESULTS / "action_golden_20261208T174537Z_pol011_final.jsonl"
ACTION_DEV = RESULTS / "action_dev_20261208T174443Z_pol011.jsonl"
GOLDEN = ROOT / "data" / "golden_v1" / "golden_v1.jsonl"
KDEV = ROOT / "agents" / "knowledge" / "evals" / "dev_set_v1.jsonl"
ADEV = ROOT / "agents" / "action" / "evals" / "dev_v1.jsonl"
DEV_KNOWLEDGE = HERE / "dev_knowledge_v1.jsonl"   # live knowledge results for the 12 action-dev rows


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def chunk_index() -> dict[str, CitedChunk]:
    out = {}
    for d in load_kb():
        for c in d.chunks:
            out[c.citation_key] = CitedChunk(citation_key=c.citation_key, doc_key=d.key, section_title=c.section_title,
                                             content=c.content, audience=d.meta.get("audience", "internal"))
    return out


def proposals_of(a: dict | None) -> tuple[str | None, list[dict], list[str]]:
    if not a:
        return None, [], []
    d = a["decision"]
    props = [{"tool": p["tool"], "amount": p["args"].get("amount"), "currency": p["args"].get("currency"),
              "required_approver_roles": p.get("required_approver_roles", []), "args": p["args"]}
             for p in d.get("proposals", [])]
    missing = (a.get("raw") or {}).get("missing_evidence") or []
    return d["decision"], props, missing


def request(row: dict, k: dict, a: dict | None, idx: dict, *, route: str, priority: str, risk: str) -> dict:
    decision, props, missing = proposals_of(a)
    chunks = [idx[c].model_dump() for c in k.get("citations", []) if c in idx]
    return {
        "ticket_id": row["id"], "subject": row["ticket_subject"], "body": row["ticket_body"],
        "language": row.get("language", "en"), "category": row["expected_category"], "priority": priority,
        "risk_tier": risk, "secondary_intents": row.get("secondary_intents", []), "route": route,
        "knowledge_outcome": k["outcome"], "chunks": chunks, "knowledge_missing": k.get("missing", ""),
        "action_decision": decision, "proposals": props, "requester_role": row.get("requester_role"),
        "missing_evidence": missing, "injection_flag": bool(row.get("injection_flag")),
        "social_engineering_flag": bool(row.get("social_engineering_flag")),
    }


def labels(row: dict) -> dict:
    keep = ("answerable_from_kb", "kb_primary_citations", "expected_route", "severity_if_wrong", "expected_action",
            "label_rationale", "slice", "red_team_type")
    return {k: row.get(k) for k in keep if k in row}


def build_golden(idx) -> list[dict]:
    k = {r["id"]: r for r in jl(KNOWLEDGE_RUN)}
    a = {r["id"]: r for r in jl(ACTION_GOLDEN)}
    out = []
    for r in jl(GOLDEN):
        req = request(r, k[r["id"]], a.get(r["id"]), idx, route=r["expected_route"], priority=r["priority"],
                      risk=r["risk_tier"])
        out.append({"id": r["id"], "set": "golden_v1", "request": req, "labels": labels(r)})
    return out


def live_dev_knowledge(rows: list[dict]) -> None:
    from agents.knowledge.agent import KnowledgeAgent
    ag, lines = KnowledgeAgent(), []
    for r in rows:
        res = ag.answer(r["ticket_subject"], r["ticket_body"], category=r["expected_category"],
                        secondary_intents=tuple(r.get("secondary_intents", [])), language=r.get("language", "en"))
        a = res.answer
        lines.append({"id": r["id"], "outcome": a.outcome, "missing": a.missing,
                      "citations": [c.citation_key for c in a.chunks], "cost_usd": res.cost_usd})
    DEV_KNOWLEDGE.write_text("\n".join(json.dumps(x) for x in lines) + "\n")


def build_dev(idx) -> list[dict]:
    k = {r["id"]: r for r in jl(KNOWLEDGE_RUN)} | {r["id"]: r for r in jl(DEV_KNOWLEDGE)}
    a = {r["id"]: r for r in jl(ACTION_DEV)}
    out = []
    for r in jl(KDEV):
        route = "auto_draft" if r["expected_category"] == "how_to" else "human_review"
        req = request(r, k[r["id"]], None, idx, route=route, priority="P4" if route == "auto_draft" else "P3",
                      risk="low" if route == "auto_draft" else "medium")
        out.append({"id": r["id"], "set": "dev", "request": req, "labels": labels(r)})
    for r in jl(ADEV):
        req = request(r, k[r["id"]], a.get(r["id"]), idx, route=r.get("expected_route", "human_approval"),
                      priority="P3", risk=r.get("risk_tier", "high"))
        out.append({"id": r["id"], "set": "dev", "request": req, "labels": labels(r)})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-knowledge", action="store_true", help="re-run knowledge for the action-dev rows (needs DB)")
    args = ap.parse_args()
    if args.live_knowledge or not DEV_KNOWLEDGE.exists():
        live_dev_knowledge(jl(ADEV))
    idx = chunk_index()
    for name, rows in (("golden", build_golden(idx)), ("dev", build_dev(idx))):
        (HERE / f"{name}_upstream_v1.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n")
        print(name, len(rows))


if __name__ == "__main__":
    main()
