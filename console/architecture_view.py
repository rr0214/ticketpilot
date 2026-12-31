"""Architecture tab: the system diagram, lit up by the recorded run of a real demo ticket.

One diagram answers two questions: what are the parts, and did they actually run? Every time, cost and model on the
page comes from pipeline_runs.steps, which the orchestrator wrote when the ticket was processed. The person and
executor boxes read the live approval state, so approving the refund on the dashboard changes this page. Pure
functions, no Streamlit and no model calls: app.py renders the HTML.
"""
from __future__ import annotations

import html
from typing import Any

REPO = "https://github.com/rr0214/ticketpilot"
# The only demo-related trace made public. It is an eval ticket (GS-031), a near twin of the fake CFO demo ticket.
PUBLIC_TRACE = ("https://us.cloud.langfuse.com/project/cmxeynf2c00raad0hpw3z9prl/traces/"
                "668aee9707da725e6157e5a4f9a7129b")

# key -> (kind, title, job, code path). kind: ai = calls a model, code = plain code, person = a human decides.
NODES = {
    "triage": ("ai", "Triage", "Reads and sorts it", "agents/triage/agent.py"),
    "rules": ("code", "Safety rules", "Which agents may run", "orchestrator/routes.py"),
    "retrieve": ("ai", "Knowledge", "Finds help and policy", "agents/knowledge/agent.py"),
    "propose": ("ai", "Action", "Suggests a fix", "agents/action/agent.py"),
    "investigate": ("ai", "Investigation", "Digs through records", "agents/investigation/agent.py"),
    "route": ("code", "Router", "Picks who gets it", "orchestrator/pipeline.py"),
    "draft": ("ai", "Drafting", "Writes the reply", "agents/drafting/agent.py"),
    "person": ("person", "Approval", "Makes the decision", "orchestrator/approval_gate.py"),
    "executor": ("code", "Executor", "Pays exactly once", "executor/runner.py"),
}
KIND = {"ai": "AI model", "code": "Plain code", "person": "Person"}
CATEGORY = {"how_to": "How-to question", "billing_dispute": "Billing problem", "api_bug": "Technical issue",
            "account_change": "Account change", "outage": "Outage"}
ROUTE = {"auto_draft": "Reply for a person to check", "human_approval": "Needs a person's approval",
         "human_review": "Sent to a person", "security_review": "Sent to a security check"}


def model_name(model: str | None) -> str:
    """claude-haiku-5-5 -> Haiku 5.5"""
    parts = (model or "").removeprefix("claude-").split("-")
    return f"{parts[0].capitalize()} {'.'.join(parts[1:])}".strip()


def money(cents: int | None) -> str:
    v = (cents or 0) / 100
    return f"${v:,.0f}" if v == int(v) else f"${v:,.2f}"


def steps(t: dict[str, Any], execution: dict | None = None) -> dict[str, dict]:
    """One entry per node: state (ran | off | wait | stop), what happened, and the recorded model, time and cost."""
    pl, tr = t["pipeline"], t["triage"]
    ran = {s["step"]: s for s in pl["steps"] if s["model_called"]}
    out: dict[str, dict] = {k: {"state": "off", "text": "Not needed"} for k in NODES}

    def did(key: str, text: str) -> None:
        if key in ran:
            s = ran[key]
            out[key] = {"state": "ran", "text": text, "model": model_name(s["model"]),
                        "ms": s["latency_ms"], "cost": float(s["cost_usd"])}

    flagged = bool(tr["injection_flag"] or tr["social_engineering_flag"])
    did("triage", "Scam signs found" if flagged else f"{CATEGORY[tr['category']]}, {tr['priority']}")
    cites = (t["knowledge"] or {}).get("citations", [])
    did("retrieve", f"Found {len(cites)} section{'' if len(cites) == 1 else 's'}" if cites else "No answer found")
    act = t["actions"][0] if t["actions"] else None
    amount = money(act["amount_cents"]) if act and act.get("amount_cents") else ""
    what = f"{amount} {act['action_type'].replace('_', ' ')}".strip() if act else ""
    did("propose", f"Suggested a {what}" if act else "Suggested nothing")
    did("investigate", "Looked up the records")
    did("draft", "Reply written")

    if flagged:
        out["rules"] = {"state": "stop", "text": "Stopped. No other AI sees it"}
        for k in ("retrieve", "propose", "investigate", "draft"):
            if out[k]["state"] == "off":
                out[k]["text"] = "Never ran"
        out["person"] = {"state": "wait", "text": "Must verify the sender"}
        out["executor"]["text"] = "Nothing to pay"
    else:
        n = sum(k in ran for k in ("retrieve", "propose", "investigate", "draft"))
        out["rules"] = {"state": "ran", "text": f"Let {n} more agent{'' if n == 1 else 's'} run"}
        out["person"] = {"state": "wait", "text": "Checks the reply first"}
    out["route"] = {"state": "ran", "text": ROUTE.get(pl["route"], "Sent to a person")}

    if act and not flagged:
        who = (act.get("approved_by") or "a person").removeprefix("human:").capitalize()
        status = act["status"]
        if status == "pending":
            out["person"] = {"state": "wait", "text": f"Waiting: approve {amount or 'it'}?"}
            out["executor"] = {"state": "off", "text": "Locked until approved"}
        elif status == "rejected":
            out["person"] = {"state": "ran", "text": f"{who} declined it"}
            out["executor"] = {"state": "off", "text": "Nothing to pay"}
        else:
            out["person"] = {"state": "ran", "text": f"{who} approved {amount or 'it'}"}
            if execution and execution["status"] == "succeeded":
                out["executor"] = {"state": "ran", "text": f"Paid {amount} once"}
            elif status == "failed" or (execution and execution["status"] == "failed"):
                out["executor"] = {"state": "stop", "text": "Stopped, not paid"}
            else:
                out["executor"] = {"state": "wait", "text": "Approved, not paid yet"}
    return out


def totals(t: dict[str, Any]) -> dict[str, float]:
    """Whole run, plus what plain code added: total time minus the AI steps (knowledge and action overlap)."""
    pl = t["pipeline"]
    ms = {s["step"]: s["latency_ms"] for s in pl["steps"]}
    ai = (ms.get("triage", 0) + max(ms.get("retrieve", 0), ms.get("propose", 0)) + ms.get("investigate", 0)
          + ms.get("draft", 0))
    return {"calls": sum(1 for s in pl["steps"] if s["model_called"]), "ms": pl["latency_ms"],
            "cost": float(pl["cost_usd"]), "code_ms": max(pl["latency_ms"] - ai, 0)}


def _date(t: dict[str, Any]) -> str:
    d = t["pipeline"]["created_at"]
    return f"{d:%b} {d.day}, {d.year}"


def _facts(s: dict) -> str:
    return f"{s['ms'] / 1000:.1f}s · {s['cost'] * 100:.2f}¢" if "ms" in s else ""


def _node(key: str, all_steps: dict[str, dict]) -> str:
    s, (kind, title, job, _) = all_steps[key], NODES[key]
    e = html.escape
    tag = s.get("model") or KIND[kind]
    facts = _facts(s)
    return (f'<div class="ar-node ar-{kind} ar-{s["state"]}"><div class="k">{e(tag)}</div>'
            f'<div class="t">{e(title)}</div><div class="j">{e(job)}</div>'
            f'<div class="r">{e(s["text"])}</div>' + (f'<div class="f">{facts}</div>' if facts else "") + '</div>')


def diagram(t: dict[str, Any], execution: dict | None = None) -> str:
    s = steps(t, execution)
    arrow = '<div class="ar-arrow"></div>'
    group = ('<div class="ar-group"><div class="g">Specialists</div>'
             + _node("retrieve", s) + _node("propose", s) + _node("investigate", s) + '</div>')
    cols = [_node("triage", s), _node("rules", s), group, _node("route", s), _node("draft", s), _node("person", s),
            _node("executor", s)]
    legend = "".join(f'<span class="ar-key ar-{k}">{v}</span>' for k, v in KIND.items())
    return (f'<div class="ar-legend">{legend}<span class="ar-hint">A real run, saved {_date(t)}. Faded boxes did not run.</span></div>'
            f'<div class="ar-flow">{arrow.join(cols)}</div>')


def summary(t: dict[str, Any]) -> str:
    x = totals(t)
    code = f"{x['code_ms'] / 1000:.2f}s" if x["code_ms"] >= 10 else "under 0.01s"
    cells = [("AI model calls", f"{x['calls']}"), ("Total time", f"{x['ms'] / 1000:.1f}s"),
             ("Total AI cost", f"{x['cost'] * 100:.2f}¢"), ("Time added by plain code", code)]
    return '<div class="ar-sum">' + "".join(
        f'<div><span class="l">{a}</span><span class="v">{b}</span></div>' for a, b in cells) + '</div>'


def receipt(t: dict[str, Any], execution: dict | None = None) -> str:
    """The same run as a table, each row linked to the code that did it."""
    e = html.escape
    rows = ""
    for key, s in steps(t, execution).items():
        kind, title, _, path = NODES[key]
        cost = f"{s['cost'] * 100:.3f}¢" if "cost" in s else ""
        secs = f"{s['ms'] / 1000:.2f}s" if "ms" in s else ""
        rows += (f'<tr class="ar-{s["state"]}"><td class="m">{title}</td><td>{e(s.get("model") or KIND[kind])}</td>'
                 f'<td>{e(s["text"])}</td><td>{secs}</td><td>{cost}</td>'
                 f'<td><a href="{REPO}/blob/main/{path}" target="_blank" rel="noopener">{path}</a></td></tr>')
    return ('<table class="ar-tbl"><tr><th>Step</th><th>Done by</th><th>What happened</th><th>Time</th><th>Cost</th>'
            f'<th>Code</th></tr>{rows}</table>')


def proof(t: dict[str, Any]) -> str:
    link = lambda url, text: f'<a href="{url}" target="_blank" rel="noopener">{text}</a>'  # noqa: E731
    cards = [
        ("Recorded", f"Real AI models processed this ticket on {_date(t)}. This page shows that saved run, so opening it "
                     "makes no new AI calls."),
        ("Live", "Approvals, refunds and the stop switches run now, on a real database. Approve the $480 refund on the "
                 "dashboard and this diagram updates."),
        ("Made up", "The company, customers and payments are fictional. No real money moves."),
    ]
    links = " · ".join([link(REPO, "All the code"), link(f"{REPO}/tree/main/tests", "The tests"),
                        link(f"{REPO}/tree/main/evals/results", "Every saved eval run"),
                        link(PUBLIC_TRACE, "A full AI trace: a similar fake CFO email from the test set")])
    return ('<div class="ar-proof">' + "".join(f'<div><b>{a}</b><span>{b}</span></div>' for a, b in cards)
            + f'</div><div class="ar-links">Check it yourself: {links}</div>')


CSS = """<style>
.ar-legend{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:.2rem 0 .7rem}
.ar-key{font-size:.8rem;font-weight:650;padding:3px 11px;border-radius:999px;border:1.5px solid}
.ar-hint{color:#64748B;font-size:.82rem;margin-left:4px}
.ar-ai{--c:#4F46E5;--b:#EEF2FF}.ar-code{--c:#475569;--b:#F1F5F9}.ar-person{--c:#B45309;--b:#FFF7E6}
.ar-key{color:var(--c);background:var(--b);border-color:var(--c)}
.ar-flow{display:flex;align-items:center;background:#fff;border:1px solid #E8EAF0;border-radius:16px;padding:18px 14px}
.ar-node{flex:1 1 0;min-width:0;background:var(--b);border:1.5px solid var(--c);border-radius:12px;padding:10px 11px;line-height:1.3}
.ar-node .k{color:var(--c);font-size:.72rem;font-weight:700}
.ar-node .t{color:#0F172A;font-weight:700;font-size:1rem;letter-spacing:-.01em}
.ar-node .j{color:#64748B;font-size:.78rem}
.ar-node .r{color:#0F172A;font-size:.82rem;font-weight:600;margin-top:.45rem}
.ar-node .f{color:#475569;font-size:.76rem;margin-top:.1rem}
.ar-node.ar-off{background:#fff;border:1.5px dashed #CBD5E1}
.ar-node.ar-off .k,.ar-node.ar-off .t,.ar-node.ar-off .j,.ar-node.ar-off .r{color:#94A3B8}
.ar-node.ar-stop{background:#FEF2F2;border:2px solid #DC2626}.ar-node.ar-stop .k,.ar-node.ar-stop .r{color:#B42318}
.ar-node.ar-wait{box-shadow:0 0 0 3px rgba(245,158,11,.25)}
.ar-group{flex:1.25 1 0;min-width:0;border:1px solid #E2E8F0;border-radius:14px;padding:8px;display:flex;flex-direction:column;gap:7px;background:#FCFCFE}
.ar-group .g{font-size:.76rem;font-weight:650;color:#64748B;padding-left:3px}.ar-group .ar-node{flex:none}
.ar-arrow{flex:0 0 18px;height:2px;background:#94A3B8;position:relative;margin:0 3px}
.ar-arrow:after{content:"";position:absolute;right:-1px;top:-4px;border-left:7px solid #94A3B8;border-top:5px solid transparent;border-bottom:5px solid transparent}
.ar-sum{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:12px 0 4px}
.ar-sum>div{background:#fff;border:1px solid #E8EAF0;border-radius:12px;padding:9px 14px;display:flex;flex-direction:column}
.ar-sum .l{color:#64748B;font-size:.82rem}.ar-sum .v{font-size:1.3rem;font-weight:700;letter-spacing:-.02em}
.ar-proof{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin:1.2rem 0 .7rem}
.ar-proof b{display:block;font-size:1rem}.ar-proof span{color:#475569;font-size:.9rem;line-height:1.45}
.ar-links{font-size:.9rem;color:#475569;margin-bottom:.8rem}
.ar-tbl{width:100%;border-collapse:collapse;font-size:.88rem;background:#fff}
.ar-tbl th{text-align:left;color:#475569;padding:7px 10px;border-bottom:1px solid #E2E8F0}
.ar-tbl td{padding:7px 10px;border-bottom:1px solid #F1F3F7}.ar-tbl td.m{font-weight:650}
.ar-tbl tr.ar-off td{color:#94A3B8}
@media (max-width:1000px){.ar-flow{flex-direction:column;align-items:stretch}.ar-node,.ar-group{flex:none}
.ar-arrow{width:2px;height:16px;flex:none;margin:3px auto}
.ar-arrow:after{right:-4px;top:auto;bottom:-1px;border-top:7px solid #94A3B8;border-left:5px solid transparent;border-right:5px solid transparent;border-bottom:none}
.ar-sum{grid-template-columns:1fr 1fr}.ar-proof{grid-template-columns:1fr}.ar-tbl{display:block;overflow-x:auto}}
</style>"""
