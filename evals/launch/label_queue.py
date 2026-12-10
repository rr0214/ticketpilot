"""ONE Langfuse queue for Rebecca to confirm golden_v2's draft labels: "golden_v2 label review".

    python -m evals.launch.label_queue evals/results/e2e_<run>.jsonl

What goes in (in this order), each as the pipeline trace of that ticket, with a comment showing the DRAFT label:
  1. every row with a review_flag (a policy or boundary call only Rebecca can make)
  2. every row where the pipeline disagreed with the draft label (route or action): either the agent is wrong or
     the label is; a human adjudicates. This is the standard "review the disagreements" shortcut.
  3. a random 10 of the rows where they agreed (spot check: agreement can mean both are wrong)
Score configs: "golden_v2 label" (label right / label wrong / unsure) + the existing "open coding" note.
Claude never writes scores into this queue. Idempotent: re-running skips items already in the queue.
"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

import requests

from shared.llm import ROOT

from .by_family import exact

QUEUE = "golden_v2 label review"
CONFIG = "golden_v2 label"


def _api():
    b = os.environ.get("LANGFUSE_BASE_URL") or os.environ["LANGFUSE_HOST"]
    auth = (os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"])

    def call(method, path, **kw):
        r = requests.request(method, b.rstrip("/") + "/api/public/" + path, auth=auth, timeout=30, **kw)
        r.raise_for_status()
        return r.json() if r.content else {}
    return call


def select(golden: dict, results: dict, sample: int = 10) -> list[tuple[str, str]]:
    flagged = [i for i, g in golden.items() if g.get("review_flag")]
    dis = []
    for i, r in results.items():
        g = golden[i]
        e = g.get("expected_action")
        if i in flagged:
            continue
        if r["route"] != g["expected_route"] or (e and not any(exact(p, e) for p in (r.get("action") or {}).get("proposals", []))):
            dis.append(i)
    agree = sorted(set(results) - set(flagged) - set(dis))
    random.Random(5).shuffle(agree)
    fam_rank = {"outage": 0, "security": 1, "money": 2, "account": 3, "technical": 4, "how_to": 5}
    dis.sort(key=lambda i: (fam_rank[golden[i]["launch_family"]], i))
    return [(i, "1 policy call") for i in sorted(flagged)] + [(i, "2 disagreement") for i in dis] + \
           [(i, "3 spot check") for i in agree[:sample]]


def comment(g: dict, r: dict, why: str) -> str:
    props = (r.get("action") or {}).get("proposals", [])
    lines = [f"**{g['id']} · {why}** · type `{g['ticket_type']}` ({g['launch_family']})", "",
             f"DRAFT LABEL: {g['expected_category']} / {g['priority']} / risk {g['risk_tier']} -> route **{g['expected_route']}**"
             + (f"; action {g['expected_action']['tool']} {json.dumps(g['expected_action']['args'])}" if g.get("expected_action") else "; no action"),
             f"PIPELINE DID: route **{r['route']}**" + (f"; proposed {props[0]['tool']} {json.dumps(props[0]['args'])}" if props else "; no proposal")]
    if g.get("review_flag"):
        lines += ["", f"QUESTION FOR YOU: {g['review_flag']}"]
    lines += ["", "Score `golden_v2 label`: is the DRAFT LABEL right? If wrong, write the right one in `open coding`."]
    return "\n".join(lines)


def main(results_path: Path) -> int:
    api = _api()
    golden = {json.loads(x)["id"]: json.loads(x) for x in (ROOT / "data/golden_v2/golden_v2.jsonl").read_text().splitlines() if x}
    results = {json.loads(x)["id"]: json.loads(x) for x in results_path.read_text().splitlines() if x}
    configs = {c["name"]: c for c in api("GET", "score-configs", params={"limit": 100})["data"]}
    if CONFIG not in configs:
        configs[CONFIG] = api("POST", "score-configs", json={
            "name": CONFIG, "dataType": "CATEGORICAL", "description": "Is golden_v2's DRAFT label right for this ticket?",
            "categories": [{"label": "label right", "value": 1}, {"label": "label wrong", "value": 0},
                           {"label": "unsure", "value": 2}]})
    queues = {q["name"]: q for q in api("GET", "annotation-queues", params={"limit": 100})["data"]}
    picks = select(golden, results)
    order = ROOT / "data" / "golden_v2" / "review_order.md"
    order.write_text("# golden_v2 review order\n\nWork top to bottom. Section 1 is the minimum before freezing.\n\n"
                     + "\n".join(f"- [ ] {gid} ({why[2:]}) `{golden[gid]['ticket_type']}`: {golden[gid]['ticket_subject']}"
                                  for gid, why in picks) + "\n")
    q = queues.get(QUEUE)
    if q is None:
        # Langfuse Cloud's public API cannot create annotation queues (405, checked 2026-12-10); the UI can.
        print(f"Create an empty queue named '{QUEUE}' in Langfuse (Annotation Queues > New queue, score configs "
              f"'{CONFIG}' + 'open coding'), then re-run. Review order written to {order}.", file=sys.stderr)
        return 2
    have = {i["objectId"] for i in api("GET", f"annotation-queues/{q['id']}/items", params={"limit": 500}).get("data", [])}
    project = api("GET", "projects")["data"][0]["id"]
    added = 0
    for gid, why in picks:
        tid = results[gid].get("trace_id")
        if not tid or tid in have:
            continue
        api("POST", f"annotation-queues/{q['id']}/items", json={"objectId": tid, "objectType": "TRACE"})
        api("POST", "comments", json={"projectId": project, "objectType": "TRACE", "objectId": tid,
                                      "content": comment(golden[gid], results[gid], why)})
        added += 1
    counts = {}
    for _, why in picks:
        counts[why] = counts.get(why, 0) + 1
    print(f"queue '{QUEUE}' ({q['id']}): {added} added, {len(picks)} selected {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
