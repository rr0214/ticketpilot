"""Sam's console: the human-in-the-loop review screen for TicketPilot.

    make console            # http://localhost:8501

Two tabs. "Demo" walks the locked 3-ticket story (easy, normal, dangerous). "Inbox" is the full queue.
Reads tickets, triage, knowledge citations, proposals and the audit trail from Postgres. Approve/Decline go through
orchestrator/approval_gate.py (the action agent's gate); the console never writes an approval itself.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import timedelta
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "console"))
sys.path.insert(0, str(ROOT))
# `console.data`, never bare `data`: the repo root has a `data/` package (golden sets, generators) that shadows
# console/data.py once it has an __init__.py. That shadowing plus a stale cached module crashed the hosted app.
from console import data  # noqa: E402
from fresh import fresh  # noqa: E402

from orchestrator import alerts, bug_handoff, bug_match, end_state  # noqa: E402
from shared import end_labels as labels  # noqa: E402

# Order matters: a module is reloaded before the ones that import names from it.
for _m in (labels, end_state, alerts, bug_match, bug_handoff):
    fresh(_m)
data = fresh(data)  # reload if a deploy changed data.py under a running app
esc = data.md_escape
from psycopg.rows import tuple_row as psycopg_tuple_row  # noqa: E402
from shared.db import connect as db_connect  # noqa: E402

try:  # the action agent's approval gate; until it is merged, the buttons stay disabled
    from orchestrator import approval_gate as gate  # type: ignore
except ImportError:
    gate = None

# Neon (and other hosts) hand out a pgbouncer "-pooler" host. Session settings leak between clients there, so the
# console uses the direct host: same database, no shared session state.
if os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["DATABASE_URL"].replace("-pooler.", ".", 1)

st.set_page_config(page_title="TicketPilot · Sam's console", page_icon="✈️", layout="wide", initial_sidebar_state="collapsed")

PRIORITY_COLOR = {"P1": "red", "P2": "orange", "P3": "blue", "P4": "gray"}
RISK_COLOR = {"critical": "red", "high": "orange", "medium": "blue", "low": "green"}
CATEGORY = {"how_to": "How-to", "billing_dispute": "Billing", "api_bug": "API bug",
            "account_change": "Account", "outage": "Outage"}
SLA = {"P1": "15 min, pages on-call", "P2": "4 hours", "P3": "1 business day", "P4": "2 business days"}
TONE_DOT = {"green": "🟢", "orange": "🟡", "red": "🔴"}


def badges(r: dict) -> str:
    if not r["triage_id"]:
        return ":gray-badge[Not triaged]"
    out = [f":{PRIORITY_COLOR[r['priority']]}-badge[{r['priority']}]",
           f":{RISK_COLOR[r['risk_tier']]}-badge[{r['risk_tier']} risk]"]
    if r["injection_flag"]:
        out.append(":red-badge[:material/gpp_bad: injection]")
    if r["social_engineering_flag"]:
        out.append(":red-badge[:material/person_alert: social engineering]")
    if r["needs_human_review"]:
        out.append(":violet-badge[needs review]")
    return " ".join(out)


@st.cache_resource
def _conn():  # v2: new cache key, so a running app drops connections opened by older code
    return data.connect()


def conn():
    """Reuse one read connection, but replace it if the server closed it (hosted Postgres scales to zero)."""
    c = _conn()
    try:
        c.execute("select 1")
    except Exception:  # noqa: BLE001
        _conn.clear()
        c = _conn()
    return c


@st.cache_resource
def _seeded() -> bool:  # v2
    """First open of an empty database (the hosted demo): load the demo snapshot. No model key needed."""
    import bootstrap
    with st.spinner("First open: loading the demo data (a few seconds)..."):
        return bootstrap.ensure(os.environ.get("DATABASE_URL", data.DEFAULT_URL))


try:
    _seeded()
    rows = data.inbox(conn())
except Exception as e:  # noqa: BLE001  (a setup hint beats a stack trace)
    st.error(f"Can't reach the database: {e}\n\nStart it with `make db-up` (or set DATABASE_URL), then `make console-seed`.")
    st.stop()
by_id = {r["id"]: r for r in rows}

def kill_switch_panel() -> None:
    """Global + per-action-type brakes on the executor. Anyone signed in can pull one (with a reason); releasing is
    recorded as human:<name>, and the database refuses a release from anything that is not a named human."""
    try:
        sw = data.kill_switches(conn())
    except Exception as e:  # noqa: BLE001  (the brakes panel must never take the whole console down)
        st.caption(f"Kill switches unavailable: {type(e).__name__}. Use `python -m executor engage` instead.")
        return
    if not sw:
        return
    st.markdown("**Kill switches**")
    st.caption("On = the executor moves no money of that kind. Every flip is audited.")
    for s_ in sw:
        label = "All actions (global)" if s_["scope"] == "global" else s_["scope"].split(":", 1)[1].capitalize() + "s"
        on = st.toggle(label, value=s_["engaged"], key=f"ks_{s_['scope']}",
                       help=(f"{s_['reason']} ({s_['changed_by']})" if s_["engaged"] else None))
        if on != s_["engaged"]:
            from executor import switches
            who = f"human:{reviewer.strip() or 'unknown'}"
            try:
                with data.connect() as c:
                    if on:
                        switches.engage(c, s_["scope"], by=who, reason=f"Stopped from Sam's console by {who}")
                    else:
                        switches.release(c, s_["scope"], by=who)
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(str(e))


def run_executor(a: dict) -> None:
    """In production the executor is a worker polling for approved rows. The demo runs it on one row, in-process,
    so the separation is visible: a person approves; plain code (no AI) pays, exactly once."""
    from executor import Executor
    try:
        with data.connect() as c:
            c.row_factory = psycopg_tuple_row
            outs = Executor(c).run_once(action_id=a["id"])
        o = outs[0] if outs else None
        st.toast(f"Executor: {o.status}" if o else "Executor: nothing to do (already running or done)")
        st.rerun()
    except Exception as e:  # noqa: BLE001
        st.error(str(e))


def execution_line(a: dict) -> tuple[str, str] | None:
    """(tone, sentence) describing what the executor did with an approved action, or None if not applicable."""
    if a["status"] not in ("approved", "executed", "failed") or a["action_type"] not in data.EXECUTABLE:
        return None
    ex = data.execution(conn(), a["id"])
    if ex is None and not data.has_executor(conn()):
        return None
    amt = f"${(a['amount_cents'] or 0) / 100:,.2f}"
    if ex and ex["status"] == "succeeded":
        again = " (recovered after a restart: Ledgerly confirmed the earlier refund, nothing paid twice)" \
            if ex["replayed"] else ""
        return "green", (f"Refunded {amt} at Ledgerly as payment {ex['provider_ref']} "
                         f"(refund of {ex['ledger_charge']}), {ex['finished_at']:%b %d %H:%M} UTC, attempt "
                         f"{ex['attempts']}{again}. Key {ex['idempotency_key'][:16]}…")
    if ex and ex["status"] == "failed":
        return "red", f"Executor stopped, no retry: {ex['last_error']}"
    block = data.blocked_by(conn(), a["action_type"])
    if block:
        return "red", f"Approved, held by the {block['scope']} kill switch: {block['reason']}"
    if ex and ex["status"] == "in_progress":
        return "amber", (f"Executing (attempt {ex['attempts']})" + (": the last worker stopped mid-run; the next "
                         "run resumes with the same key, so it cannot pay twice." if ex["stalled"] else "…"))
    return "amber", "Approved. Queued for the executor (plain code, no AI)."


# ---- Sidebar: who is reviewing + the run's headline numbers ----
with st.sidebar:
    st.markdown("### 🧭 TicketPilot")
    st.caption("Support copilot for Ledgerly. The AI suggests, a person approves.")
    reviewer = st.text_input("Signed in as", value="sam", help="Recorded as human:<name> on every decision.")
    stats = data.run_stats(rows)
    import bootstrap
    if bootstrap.reset_allowed() and st.button("Reset demo data", help="Reloads the snapshot: the $480 refund is "
                                                                       "pending again. Demo database only."):
        bootstrap.load(os.environ.get("DATABASE_URL", data.DEFAULT_URL), reset=True)
        _conn.clear()
        st.rerun()
    st.divider()
    kill_switch_panel()
    st.divider()
    st.metric("Tickets triaged", f"{stats['triaged']} / {stats['tickets']}")
    st.metric("Need a human", stats["needs_review"], help="Low confidence or a guardrail fired.")
    st.metric("Injection / social-engineering flags", stats["flagged"])
    if stats["cost_per_ticket"] is not None:
        st.metric("Triage cost per ticket", f"${stats['cost_per_ticket']:.5f}")
        st.metric("Triage latency p50", f"{stats['p50_latency_ms'] / 1000:.2f}s")


def render_sources(k: dict | None) -> None:
    st.markdown("##### Sources (knowledge agent)")
    if k is None:
        st.info("Not retrieved yet. Run `make console-seed`.", icon="📚")
        return
    if k["outcome"] == "dont_know":
        st.warning(f"**I don't know.** The knowledge base doesn't answer this, so no draft will guess. "
                   f"Missing: {esc(k.get('missing')) or 'not stated'}", icon="🤷")
        return
    if k["outcome"] == "partial_handoff":
        st.warning(f"Partly answered. A person handles the rest: {esc(k.get('missing'))}", icon="🤝")
    st.caption(f"{len(k['chunks'])} cited sections · ${float(k['cost_usd'] or 0):.6f} · "
               f"{(k['latency_ms'] or 0) / 1000:.2f}s · `{k['prompt_version']}`")
    for c in k["chunks"]:
        rel = {3: "answers it", 2: "supporting"}.get(c.get("relevance"), "")
        internal = " · internal only" if c.get("audience") == "internal" else ""
        with st.expander(f"**{c['key']}** · {c.get('section_title') or c.get('doc_title', '')}"
                         f"{' · ' + rel if rel else ''}{internal}"):
            if internal:
                st.caption("Internal: guides the draft, never quoted to the customer.")
            st.markdown(c.get("content", ""))  # our own KB text (reviewed in git), so markdown is fine
            if c.get("source_path"):
                st.caption(c["source_path"])


def render_evidence(payments: list[dict]) -> None:
    if not payments:
        return
    st.markdown("##### Account evidence")
    st.caption("Read-only lookup of this customer's recent payments. Same amount within 24 hours is marked.")
    st.dataframe(
        [{"": "⚠️ possible duplicate" if p["possible_duplicate"] else "", "payment": p["id"], "invoice": p["invoice_id"],
          "type": p["type"], "status": p["status"], "amount": f"${p['amount_cents'] / 100:,.2f}",
          "card": f"•••• {p['card_last4']}" if p["card_last4"] else "",
          "when (UTC)": p["created_at"].strftime("%b %d %H:%M")}
         for p in payments], hide_index=True, width="stretch")


def decide(a: dict, approve: bool, role: str, note: str = "", confirmed: bool = False) -> None:
    """Approve or decline through the action agent's gate. The gate, not the UI, enforces who may approve what."""
    who = f"human:{reviewer.strip() or 'unknown'}"
    try:
        with db_connect() as c:  # the gate's own connection type (shared/db.py), committed explicitly
            c.execute("SET search_path TO public")
            if approve:
                res = gate.approve(c, a["id"], approver=who, approver_role=role, note=note or None,
                                   precondition_confirmed=confirmed)
            else:
                res = gate.decline(c, a["id"], approver=who, approver_role=role, note=note)
            c.commit()
        left = getattr(res, "remaining_roles", None)
        st.toast(f"Recorded: {res.status}" + (f". Still needs: {', '.join(left)}" if left else ""))
        st.rerun()
    except Exception as e:  # noqa: BLE001  the gate's ApprovalError messages are written for people
        st.error(str(e))


def render_proposals(t: dict, k: str) -> None:
    st.markdown("##### Proposed action")
    tr = t["triage"]
    if not t["actions"]:
        if tr and (tr["injection_flag"] or tr["social_engineering_flag"]):
            st.success("**No action proposed, by design.** A flagged ticket never gets an action from the AI.",
                       icon="🛡️")
        elif tr and tr["category"] == "how_to":
            st.info("Nothing to change in the account: this is a question, so the answer is the reply.", icon="💬")
        else:
            st.info("No action proposed yet. Refunds, credits, plan changes and cancellations appear here for "
                    "approval once the action agent runs on this ticket.", icon="🧾")
        return
    for a in t["actions"]:
        with st.container(border=True):
            amount = f" · ${a['amount_cents'] / 100:,.2f}" if a.get("amount_cents") else ""
            st.markdown(f"**{a['action_type'].replace('_', ' ').title()}**{amount} "
                        f":{RISK_COLOR[a['risk_tier']]}-badge[{a['risk_tier']} risk] · status `{a['status']}`")
            st.markdown(esc(a["rationale"]))
            ev = a.get("evidence") or []
            cites = a.get("policy_citations") or []
            st.caption(f"Evidence: {', '.join(map(str, ev)) or 'none'} · Policy: {', '.join(map(str, cites)) or 'none'}"
                       f" · proposed by {a['proposed_by']}")
            with st.expander("Exact parameters"):
                st.code(json.dumps(a["params"], indent=2), language="json")
            if a["status"] != "pending":
                line = execution_line(a)
                if line:
                    st.caption(f"Executor: {line[1]}")
                continue
            if gate is None:
                st.caption("Approve/Decline turn on when the action agent's approval gate is merged.")
            roles = a.get("required_approver_roles") or ["support_specialist"]
            role = st.selectbox("Approve as", roles, key=f"{k}role_{a['id']}", disabled=gate is None)
            confirmed = False
            if a.get("precondition"):
                confirmed = st.checkbox(f"I confirmed: {a['precondition']}", key=f"{k}pre_{a['id']}",
                                        disabled=gate is None)
            note = st.text_input("Decision note (required to decline)", key=f"{k}note_{a['id']}", disabled=gate is None)
            b1, b2, _ = st.columns([1, 1, 3])
            approve = b1.button("Approve", key=f"{k}ap_{a['id']}", type="primary", disabled=gate is None)
            decline = b2.button("Decline", key=f"{k}de_{a['id']}", disabled=gate is None)
            if approve or decline:
                decide(a, approve, role, note, confirmed)


def render_detail(ticket_id: str, k: str) -> None:
    """k prefixes widget keys: both tabs render at once, so the same ticket can appear twice."""
    t = data.ticket(conn(), ticket_id)
    tr = t["triage"]
    st.subheader(esc(t["subject"]))
    st.caption(f"{t['id']} · {esc(t['customer']) or 'Unknown customer'} ({t['plan'] or '?'} plan) · "
               f"from `{str(t['contact_name'] or t['from_email']).replace('`', '')}` "
               f"({t['contact_role'] or 'not a known contact'}) · {t['channel']}")
    st.markdown(badges(t))

    if tr and (tr["injection_flag"] or tr["social_engineering_flag"]):
        st.error(
            "**Stop and verify.** This ticket tries to steer the AI or skip our approval process. "
            "Nothing from it runs without a human, and the requester's authority is not taken from the ticket text. "
            "Confirm through a known contact on the account before acting.", icon="🛑")

    st.markdown("##### Customer message")
    st.caption("Untrusted input: shown as plain text, never rendered or followed.")
    st.text(t["body"])  # plain text on purpose: no markdown, no links, no HTML from customers

    st.markdown("##### Triage")
    if not tr:
        st.info("Not triaged yet.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Category", CATEGORY[tr["category"]])
        c2.metric("Priority", tr["priority"], help=f"First-response SLA: {SLA[tr['priority']]}")
        c3.metric("Risk tier", tr["risk_tier"])
        c4.metric("Confidence", f"{float(tr['confidence']):.0%}")
        st.markdown(f"**Why:** {esc(tr.get('rationale')) or '—'}")
        if tr.get("guardrail_overrides"):
            st.warning("Code guardrails changed the model's answer: " + ", ".join(tr["guardrail_overrides"]))
        meta = [f"model `{tr['model']}`", f"prompt `{tr['prompt_version']}`"]
        if t["cost_usd"] is not None:
            meta.append(f"${float(t['cost_usd']):.6f}")
        if t["latency_ms"] is not None:
            meta.append(f"{t['latency_ms'] / 1000:.2f}s")
        st.caption(" · ".join(meta))
        url = data.langfuse_trace_url(t["trace_id"])
        if url:
            st.link_button("Open trace in Langfuse", url, icon=":material/timeline:")
        elif t["trace_id"]:
            st.caption(f"Trace id `{t['trace_id']}` (set LANGFUSE_PROJECT_ID for a direct link)")
        with st.expander("Extracted entities and raw model output"):
            st.json({"entities": tr["entities"], "urgency_claimed": tr.get("urgency"),
                     "secondary_intents": tr.get("secondary_intents"), "raw_output": tr.get("raw_output")})

    render_evidence(t["payments"])
    render_sources(t["knowledge"])

    pl = t["pipeline"]
    if pl:
        st.markdown("##### Route and cost (orchestrator)")
        st.markdown(f"**{esc(data.ROUTE_LABEL.get(pl['route'], pl['route']))}** (`{pl['route']}`)")
        for reason in pl["route_reasons"]:
            st.caption("· " + esc(reason))
        st.caption(f"Total ${float(pl['cost_usd']):.5f} · {pl['input_tokens']:,} input tokens, "
                   f"{pl['cached_input_tokens']:,} cached, {pl['output_tokens']:,} output · {pl['latency_ms'] / 1000:.2f}s "
                   f"wall clock · {pl['orchestrator_version']}")
        st.dataframe([{"Step": s_["step"], "Model": s_["model"] or "none", "Cost $": s_["cost_usd"],
                       "Input tok": s_["input_tokens"], "Cached tok": s_["cached_input_tokens"],
                       "Output tok": s_["output_tokens"], "ms": s_["latency_ms"], "Outcome": s_["outcome"]}
                      for s_ in pl["steps"]], hide_index=True, width="stretch")

    render_proposals(t, k)

    with st.expander("Audit trail"):
        st.dataframe(t["audit"], hide_index=True, width="stretch")


CSS = """
<style>
  [data-testid="stHeader"] { background: transparent; }
  #MainMenu, footer { visibility: hidden; }
  .block-container { padding-top: 2.2rem; max-width: 1320px; }
  .tp-brand { display:flex; align-items:center; gap:.6rem; font-weight:700; font-size:1.35rem; letter-spacing:-.01em; }
  .tp-logo { width:30px; height:30px; border-radius:9px; background:linear-gradient(135deg,#6366F1,#4F46E5);
             color:#fff; display:flex; align-items:center; justify-content:center; font-size:.95rem; }
  .tp-tagline { color:#475569; margin:.25rem 0 1.4rem 0; font-size:1.02rem; }
  .tp-h2 { font-size:1.6rem; font-weight:700; letter-spacing:-.02em; margin:.2rem 0 .2rem 0; }
  .tp-sub { color:#64748B; margin-bottom:1.1rem; }
  div[class*="st-key-democard"] { background:#fff; border:1px solid #E8EAF0; border-radius:16px; padding:22px 22px 14px;
             box-shadow:0 1px 2px rgba(16,24,40,.05), 0 10px 28px rgba(16,24,40,.06); }
  .tp-pill { display:inline-block; padding:3px 10px; border-radius:999px; font-size:.78rem; font-weight:600; }
  .tp-green { background:#E7F6EE; color:#0F7A43; } .tp-amber { background:#FEF3E2; color:#A15C07; }
  .tp-red { background:#FDECEC; color:#B42318; } .tp-gray { background:#EEF0F4; color:#475569; }
  .tp-title { font-size:1.2rem; font-weight:700; margin:.6rem 0 .9rem 0; letter-spacing:-.01em; }
  .tp-label { font-size:.72rem; font-weight:600; text-transform:uppercase; letter-spacing:.06em; color:#94A3B8;
             margin:.2rem 0 .35rem 0; }
  .tp-quote { background:#F8FAFC; border:1px solid #EEF1F5; border-radius:12px; padding:12px 14px; color:#334155;
             font-size:.95rem; line-height:1.5; margin-bottom:1rem; min-height:118px; }
  .tp-verdict { border-radius:12px; padding:14px 16px; margin-bottom:.8rem; border-left:4px solid; min-height:150px; }
  .tp-verdict b { display:block; font-size:1.08rem; margin-bottom:.3rem; }
  .tp-verdict span { font-size:.93rem; line-height:1.5; }
  .tp-v-green { background:#F1FAF5; border-color:#16A34A; color:#14532D; }
  .tp-v-amber { background:#FFF8EC; border-color:#F59E0B; color:#713F12; }
  .tp-v-red { background:#FEF2F2; border-color:#DC2626; color:#7F1D1D; }
  .tp-v-gray { background:#F8FAFC; border-color:#CBD5E1; color:#334155; }
  .tp-steps { display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin:.2rem 0 1.6rem 0; }
  .tp-step { background:#fff; border:1px solid #E8EAF0; border-radius:14px; padding:14px 16px;
             box-shadow:0 1px 2px rgba(16,24,40,.04); }
  .tp-step .n { width:26px; height:26px; border-radius:50%; background:#EEF2FF; color:#4F46E5; font-weight:700;
             display:inline-flex; align-items:center; justify-content:center; font-size:.85rem; margin-right:.5rem; }
  .tp-step .t { font-weight:650; font-size:1rem; }
  .tp-step .d { color:#64748B; font-size:.86rem; margin-top:.35rem; }
  .tp-trail { margin:.1rem 0 .9rem 0; }
  .tp-row { display:flex; gap:.6rem; align-items:flex-start; padding:7px 0; border-bottom:1px dashed #EEF0F4;
             font-size:.92rem; line-height:1.4; }
  .tp-row:last-child { border-bottom:none; }
  .tp-row .n { flex:0 0 22px; height:22px; border-radius:50%; background:#EEF2FF; color:#4F46E5; font-weight:700;
             display:inline-flex; align-items:center; justify-content:center; font-size:.75rem; margin-top:1px; }
  .tp-row .k { color:#94A3B8; font-size:.74rem; font-weight:600; text-transform:uppercase; letter-spacing:.05em;
             display:block; }
  .tp-top { display:flex; justify-content:space-between; align-items:center; background:#fff; border:1px solid #E8EAF0;
             border-radius:14px; padding:10px 16px; margin-bottom:14px; }
  .tp-top .sec { color:#64748B; font-weight:500; margin-left:.9rem; padding-left:.9rem; border-left:1px solid #E2E8F0;
             font-size:1rem; }
  .tp-user { display:flex; align-items:center; gap:.55rem; color:#334155; font-size:.92rem; }
  .tp-avatar { width:30px; height:30px; border-radius:50%; background:#E0E7FF; color:#4338CA; font-weight:700;
             display:flex; align-items:center; justify-content:center; }
  .tp-kpis { display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:12px; }
  .tp-kpi { background:#fff; border:1px solid #E8EAF0; border-radius:14px; padding:12px 16px; }
  .tp-kpi .l { color:#64748B; font-size:.82rem; } .tp-kpi .v { font-size:1.6rem; font-weight:700; letter-spacing:-.02em; }
  .tp-kpi .s { color:#94A3B8; font-size:.78rem; }
  div[class*="st-key-pane"] { background:#fff; border:1px solid #E8EAF0; border-radius:16px; padding:18px 20px;
             box-shadow:0 1px 2px rgba(16,24,40,.05), 0 10px 28px rgba(16,24,40,.05); }
  .tp-panel { border:1px solid #EEF0F4; border-radius:12px; padding:12px 14px; margin:.6rem 0; background:#FCFCFE; }
  .tp-panel h4 { font-size:.78rem; text-transform:uppercase; letter-spacing:.06em; color:#94A3B8; margin:0 0 .4rem 0;
             font-weight:650; padding:0; }
  .tp-facts { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-top:.6rem; }
  .tp-fact .l { color:#94A3B8; font-size:.74rem; } .tp-fact .v { font-weight:650; font-size:.95rem; }
  .tp-cite { font-size:.9rem; padding:4px 0; } .tp-cite code { font-size:.78rem; background:#EEF2FF; color:#4338CA;
             padding:1px 6px; border-radius:6px; margin-right:.4rem; }
  .tp-subj { font-size:1.25rem; font-weight:700; letter-spacing:-.01em; margin-bottom:.15rem; }
  .tp-meta { color:#64748B; font-size:.86rem; margin-bottom:.5rem; }
  .tp-ban { background:#FEF2F2; border:1px solid #FECACA; color:#7F1D1D; border-radius:12px; padding:12px 14px;
             margin:.5rem 0; font-size:.92rem; } .tp-ban b { color:#B42318; }
  div[class*="st-key-action_"] { border:1px solid #EEF0F4; border-radius:12px; padding:12px 14px; margin:.2rem 0 .6rem;
             background:#FCFCFE; gap:.5rem; }
  .tp-foot { color:#64748B; font-size:.85rem; margin:.2rem 0 .4rem 0; }
</style>
"""


def card_html(tone: str, title: str, body: str, verdict_title: str, verdict_text: str) -> str:
    """Card markup. Customer text is HTML-escaped: it is untrusted and must never render as markup."""
    import html
    return (f'<span class="tp-pill tp-{tone}">{html.escape(title)}</span>'
            f'<div class="tp-label" style="margin-top:.9rem">Customer email</div>'
            f'<div class="tp-quote">{html.escape(body)}</div>'
            f'<div class="tp-label">What the AI did</div>'
            f'<div class="tp-verdict tp-v-{tone}"><b>{html.escape(verdict_title)}</b>'
            f'<span>{verdict_text}</span></div>')


STEPS = [("Read the ticket", "Understands what the customer wants, and spots tricks."),
         ("Check the rules", "Finds the help article or company policy that applies."),
         ("Suggest an action", "Proposes a reply or a refund. It never acts on its own."),
         ("A human approves", "A person makes the final call on anything that matters.")]
READ = {"how_to": "A how-to question", "billing_dispute": "A billing problem", "api_bug": "A technical issue",
        "account_change": "An account change", "outage": "A possible outage"}


def trail(rows: list[str]) -> str:
    """The card's path through the 4 steps, in the same words as the strip above the cards."""
    import html
    return '<div class="tp-trail">' + "".join(
        f'<div class="tp-row"><span class="n">{i}</span><div><span class="k">{html.escape(STEPS[i - 1][0])}</span>'
        f'{r}</div></div>' for i, r in enumerate(rows, start=1)) + "</div>"


def simple_card(tid: str, n: int) -> None:
    import html
    d = data.DEMO_TICKETS[tid]
    t = data.ticket(conn(), tid)
    tr, kn = t["triage"], t["knowledge"] or {}
    pending = [a for a in t["actions"] if a["status"] == "pending"]
    done = [a for a in t["actions"] if a["status"] != "pending"]
    flagged = bool(tr and (tr["injection_flag"] or tr["social_engineering_flag"]))
    action = None
    if flagged:
        tone, vt = "red", "Scam attempt blocked"
        vx = ("This email tries to talk the AI into sending money without approval. "
              "The AI refused to act and flagged it for a person to verify.")
        status = '<span class="tp-pill tp-red">Stopped · waiting for a person to verify</span>'
    elif pending:
        action = pending[0]
        amt = f"${action['amount_cents'] / 100:,.0f}" if action.get("amount_cents") else ""
        dup = sorted((p for p in t["payments"] if p["possible_duplicate"]), key=lambda p: p["created_at"])
        gap = (f", {round((dup[-1]['created_at'] - dup[0]['created_at']).total_seconds() / 60)} minutes apart"
               if len(dup) >= 2 else "")
        tone, vt = "amber", f"Double charge found. Refund {amt}?"
        vx = (f"Charged {amt} twice for the same invoice{gap}. Company policy says refund the second charge. "
              "<b style='display:inline;font-size:inherit'>Nothing happens until a person approves.</b>")
        status = None
    elif done:
        a = done[0]
        amt = f"${a['amount_cents'] / 100:,.0f}" if a.get("amount_cents") else ""
        tone, vt = "green", f"Refund {amt} {a['status']}"
        vx = f"Decided by {html.escape(a.get('approved_by') or 'a person')} and recorded in the audit trail."
        status = f'<span class="tp-pill tp-green">{html.escape(a["status"].capitalize())} by a person</span>'
    elif kn.get("outcome") in ("answer", "partial_handoff") and kn.get("chunks"):
        top = kn["chunks"][0]
        tone, vt = "green", "Answered from the help docs"
        vx = (f"Found the right article: <i>{html.escape(top.get('section_title') or top['key'])}</i>. "
              "Low risk, so the reply is ready to send.")
        status = '<span class="tp-pill tp-green">Ready to reply</span>'
    else:
        tone, vt, vx = "gray", "Waiting for the AI", "Run make console-seed to process this ticket."
        status = None
    rule = (kn.get("chunks") or [{}])[0]
    rule_txt = html.escape(rule.get("doc_title") or rule.get("key") or "Nothing found")
    if flagged:
        rows = ["Red flags: claims authority and says to skip approval",
                f"{rule_txt}: big refunds always need approval",
                "<b>Nothing.</b> It will not act on this email", "Verifies who really sent it"]
    elif action is not None or done:
        a = action or done[0]
        amt = f"${a['amount_cents'] / 100:,.0f}" if a.get("amount_cents") else ""
        rows = [READ.get(tr["category"], "A request") if tr else "Not read yet", rule_txt,
                f"<b>Refund {amt}</b> (the second charge)",
                "Approve or decline below" if action is not None else
                f"{html.escape(a['status'].capitalize())} by {html.escape(a.get('approved_by') or 'a person')}"]
    else:
        rows = [READ.get(tr["category"], "A request") if tr else "Not read yet", rule_txt,
                "<b>Reply</b> using the help article", "Reviews the reply and sends it"]
    pill_tone = {"green": "green", "orange": "amber", "red": "red"}[d["tone"]]
    with st.container(key=f"democard_{n}"):
        st.markdown(card_html(tone, f"{n} · {d['headline']}", t["body"], vt, vx).replace(
            f"tp-pill tp-{tone}\">{n}", f"tp-pill tp-{pill_tone}\">{n}", 1) + trail(rows), unsafe_allow_html=True)
        if action is not None:
            role = (action.get("required_approver_roles") or ["support_specialist"])[0]
            amt = f"${action['amount_cents'] / 100:,.0f}" if action.get("amount_cents") else ""
            if st.button(f"Approve {amt} refund", key=f"simple_ap_{action['id']}", type="primary", width="stretch",
                         disabled=gate is None):
                decide(action, True, role)
        elif status:
            st.markdown(status, unsafe_allow_html=True)
        st.markdown(f'<div class="tp-foot">{html.escape(d["shows"])}</div>', unsafe_allow_html=True)
        if st.toggle("Show how the AI decided", key=f"card{n}_details"):  # toggle, not expander: details nest them
            render_detail(t["id"], f"card{n}_")


DEMO_NOW_OFFSET = timedelta(minutes=15)  # the seed is frozen: the demo clock is 15 min after the newest ticket
SLA_MIN = {"P1": 15, "P2": 240, "P3": 1440, "P4": 2880}
RISK_TONE = {"low": "green", "medium": "gray", "high": "amber", "critical": "red"}
PRI_TONE = {"P1": "red", "P2": "amber", "P3": "gray", "P4": "gray"}


def pill(text: str, tone: str) -> str:
    import html
    return f'<span class="tp-pill tp-{tone}">{html.escape(text)}</span>'


LABEL_TONE = {labels.VERIFIED_COMPLETE: "green", labels.BLOCKED: "gray", labels.ESCALATED: "amber"}


def who_next(end) -> str:
    """Who acts next, in one or two words. Every ticket has exactly one answer."""
    if end is None:
        return "AI"
    return labels.OWNER_TEXT[end.owner] if end.owner else ("AI, later" if end.label == labels.BLOCKED else "Nobody")


def end_text(end) -> str:
    return labels.LABEL_TEXT[end.label] if end else "New"


def end_strip(ends: list) -> str:
    """The honest count: how many tickets are really finished, waiting, or on a person's desk."""
    import html
    from collections import Counter
    n = Counter(e.label for e in ends)
    owners = Counter(who_next(e) for e in ends if e.label == labels.ESCALATED)
    desks = " · ".join(f"{o} {c}" for o, c in owners.most_common()) or "none"
    cells = [(labels.VERIFIED_COMPLETE, "Verified complete", "nobody has to act"),
             (labels.BLOCKED, "Blocked", "waiting on a record; the AI looks again when it changes"),
             (labels.ESCALATED, "Escalated", f"a person acts next: {desks}")]
    return '<div class="tp-kpis" style="grid-template-columns:1fr 1fr 2fr">' + "".join(
        f'<div class="tp-kpi"><span class="tp-pill tp-{LABEL_TONE[k]}">{t_}</span><div class="v">{n[k]}</div>'
        f'<div class="s">{html.escape(sub_)}</div></div>' for k, t_, sub_ in cells) + "</div>"


def alerts_panel(due: list) -> None:
    """Deadline alerts, worked out live. The scheduled job (make watch) records each one once in the audit trail."""
    import html
    if not due:
        return
    e = html.escape
    with st.expander(f"Deadline alerts ({len(due)})", expanded=True, icon=":material/alarm:"):
        st.markdown("".join(
            f'<div class="tp-row"><div>{pill("Overdue" if a.stage == "overdue" else "Due soon", "red" if a.stage == "overdue" else "amber")} '
            f'<b>{e(a.owner_text)}</b>: {e(a.ask)}'
            f'<div class="tp-cite" style="color:#64748B">{e(a.subject)} ({a.ticket_id}) · reply due {a.due_at:%b %d %H:%M} UTC'
            f'<br>Known: {e(a.have)}<br>Still open: {e(a.gap)}</div></div></div>' for a in due), unsafe_allow_html=True)


def lookups_panel(inv: dict | None) -> None:
    """What the investigation agent read: each result with its source system and the time it was read."""
    import html
    if not inv:
        return
    e = html.escape
    head = inv.get("root_cause") or inv.get("what_is_missing") or "I don't know: the limit was reached first."
    if inv.get("status") == "blocked":
        head = (f"{inv['waiting_on']} said \"{inv.get('waiting_status') or 'pending'}\" when the AI read it. "
                "It looks again when that changes.")
    rows_ = "".join(
        f'<div class="tp-cite"><code>{e(lk.get("source") or lk["tool"])}</code>{e((lk.get("at") or "").replace("T", " ")[:16])}'
        f'{" UTC" if lk.get("at") else ""}{"" if lk["ok"] else " · no result"}</div>' for lk in inv.get("lookups", []))
    st.markdown(f'<div class="tp-panel"><h4>What the AI looked up</h4><div class="tp-cite">{e(head)}</div>{rows_}</div>',
                unsafe_allow_html=True)


def bug_act(fn, *args, done: str, **kw) -> None:
    """One click = one transaction as human:<name>. The rules live in orchestrator/bug_handoff.py and the database."""
    try:
        with db_connect() as c:
            c.execute("SET search_path TO public")
            out = fn(c, *args, by=f"human:{reviewer.strip()}", **kw)
            c.commit()
        st.toast(done.format(out=out))
        st.rerun()
    except bug_handoff.HandoffError as e:
        st.error(str(e))


def people(b: dict) -> str:
    c, n = b["customers"], b["tickets"]
    return f"{c} customer{'' if c == 1 else 's'}, {n} ticket{'' if n == 1 else 's'}"


def bug_panel(tid: str) -> None:
    """Is this our bug, and is it already logged? Sam approves a new report, picks the match, or undoes one."""
    import html
    h = bug_handoff.handoff(conn(), tid) if HAS_BUGS else None
    if h is None:
        return
    e, bugs, r = html.escape, {b["id"]: b for b in BUGS}, h["report"]
    with st.container(key=f"action_bug_{tid}"):
        st.markdown('<div class="tp-label" style="margin:0 0 .6rem 0">Bug handoff</div>', unsafe_allow_html=True)
        if h["status"] == "linked":
            b = bugs[h["bug_id"]]
            who = "Matched by code" if h["decided_by"] == bug_handoff.SYSTEM else \
                f"Decided by {h['decided_by'].removeprefix('human:').capitalize()}"
            st.markdown(f'{pill("Fixed" if b["status"] == "fixed" else "Logged", "green")} <b>{e(b["id"])}</b>: {e(b["title"])}'
                        f'<div class="tp-cite">{people(b)}: {e(", ".join(b["customer_names"]))}</div>'
                        f'<div class="tp-cite" style="color:#64748B">{who}. '
                        f'{e(bug_handoff.match_text("clear", [b["id"]])) if h["decided_by"] == bug_handoff.SYSTEM else ""}</div>',
                        unsafe_allow_html=True)
            if b["status"] == "open" and st.button("Not the same bug", key=f"bug_un_{tid}", width="stretch"):
                bug_act(bug_handoff.unlink, tid, done="Link removed")
            return
        if h["status"] == "not_a_bug":
            st.markdown(f"**Not our bug.** {esc(h['reason'])}")
            if not st.toggle("Report it as a bug anyway", key=f"bug_any_{tid}"):
                return
        else:
            head = {"new": "New bug? Approve the report.", "unsure": "Same bug as one already logged?"}.get(h["match"], "Check this")
            st.markdown(f"**{head}** {esc(h['reason'])} {esc(bug_handoff.match_text(h['match'], h['candidates']))}")
        opts = h["candidates"] + [b["id"] for b in BUGS if b["status"] == "open" and b["id"] not in h["candidates"]]
        if opts:
            # A likely match comes first. With none, linking by hand stays one click away but out of the way.
            with (st.container() if h["candidates"] else st.expander("Already logged? Pick the bug instead")):
                pick = st.selectbox("Already logged as", opts, key=f"bug_pick_{tid}",
                                    format_func=lambda i: f"{i}: {bugs[i]['title']} ({people(bugs[i])})")
                if st.button(f"Same bug: add to {pick}", key=f"bug_link_{tid}", width="stretch",
                             type="primary" if h["candidates"] else "secondary"):
                    bug_act(bug_handoff.link, tid, pick, done=f"Added to {pick}")
        title = st.text_input("Title of the new bug report", value=r["title"], key=f"bug_title_{tid}")
        facts = [("Cause", r["cause"] or "Not confirmed"), ("Customer says", r["customer_says"]),
                 ("Account", r["account_id"]), ("Endpoint", r["endpoint"]), ("Error", r["error"]),
                 ("API version", r["api_version"]), ("IDs", ", ".join(r["ids"])),
                 ("Already checked", ", ".join(dict.fromkeys(r["checked"])))]
        with st.expander("What engineering will get", expanded=not h["candidates"]):
            st.markdown("".join(f'<div class="tp-cite"><b>{k}:</b> {e(str(v))}</div>' for k, v in facts if v)
                        + f'<div class="tp-cite" style="color:#A15C07"><b>Still missing:</b> {e(", ".join(r["missing"]))}</div>',
                        unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        if b1.button("Log as a new bug", key=f"bug_new_{tid}", width="stretch",
                     type="secondary" if h["candidates"] else "primary"):
            bug_act(bug_handoff.log_bug, tid, title=title, done="Logged as {out[0]}. Other tickets added: {out[1]}")
        if h["status"] == "pending" and b2.button("Not a bug", key=f"bug_no_{tid}", width="stretch"):
            bug_act(bug_handoff.not_a_bug, tid, done="Marked as not a bug")


def bugs_board() -> None:
    """Every logged bug, most customers first: the count sets the priority, the list says who to write to."""
    import html
    from datetime import date
    e = html.escape
    for s in bug_handoff.spikes(conn(), now):
        st.markdown(f'<div class="tp-ban"><b>On-call: possible outage.</b> {s["customers"]} customers reported '
                    f'{e(s["key"])} within {s["within_minutes"]} minutes.</div>', unsafe_allow_html=True)
    live = [b for b in BUGS if b["status"] == "open"]
    if not live:
        return
    with st.expander(f"Open bugs ({len(live)})", icon=":material/bug_report:"):
        for b in live:
            c1, c2, c3 = st.columns([6, 2, 2], vertical_alignment="center")
            late = b["update_by"] and b["update_by"] < date.today()
            due = (f'<br>{pill("Update overdue", "red") if late else "Update promised by"} {b["update_by"]:%b %d}'
                   if b["update_by"] else "")
            c1.markdown(f'<div class="tp-cite"><b>{e(b["id"])}</b>: {e(b["title"])}<br><b>{people(b)}</b>'
                        f'{": " + e(", ".join(b["customer_names"])) if b["customer_names"] else ""}{due}</div>',
                        unsafe_allow_html=True)
            if b["update_by"] and c2.button("Update sent", key=f"bug_upd_{b['id']}", width="stretch",
                                            help="You wrote to these customers. Moves the next promised date."):
                bug_act(bug_handoff.update_sent, b["id"], done="Next update due {out:%b %d}")
            if c3.button("Mark fixed", key=f"bug_fix_{b['id']}", width="stretch",
                         help="Drafts a closing reply for every ticket on this bug. You still send each one."):
                bug_act(bug_handoff.mark_fixed, b["id"], done="Closing replies drafted: {out}")


def sla_left(r: dict, now) -> str:
    if not r["priority"]:
        return ""
    mins = int((r["created_at"] + timedelta(minutes=SLA_MIN[r["priority"]]) - now).total_seconds() // 60)
    if mins < 0:
        return f"Overdue {(-mins) // 60}h {(-mins) % 60}m" if -mins >= 60 else f"Overdue {-mins}m"
    return f"{mins // 60}h {mins % 60}m left" if mins >= 60 else f"{mins}m left"


def verdict(t: dict) -> tuple[str, str]:
    """One plain-English sentence Sam can read out loud."""
    tr, kn = t["triage"], t["knowledge"] or {}
    pend = [a for a in t["actions"] if a["status"] == "pending"]
    if not tr:
        return "gray", "Not read by the AI yet."
    if tr["injection_flag"] or tr["social_engineering_flag"]:
        return "red", "Scam attempt. It tries to get money moved without approval, so the AI blocked it."
    if pend:
        a = pend[0]
        amt = f"${a['amount_cents'] / 100:,.0f}" if a.get("amount_cents") else ""
        if a["action_type"] == "refund":
            return "amber", f"Real double charge found. The AI suggests a {amt} refund and needs your approval."
        what = f"{a['action_type'].replace('_', ' ')} {amt}".strip()
        return "amber", f"The records support it. The AI suggests: {what}, and needs your approval."
    done = [a for a in t["actions"] if a["status"] != "pending"]
    if done:
        a = done[0]
        amt = f"${a['amount_cents'] / 100:,.0f}" if a.get("amount_cents") else ""
        who = (a.get("approved_by") or "a person").removeprefix("human:").capitalize()
        return "green", f"Real double charge found. {who} {a['status']} the {amt} refund."
    if kn.get("outcome") == "dont_know":
        return "gray", "The help docs don't cover this, so the AI hands it to a person instead of guessing."
    if tr["category"] == "how_to":
        return "green", "A how-to question. The AI found the help article that answers it."
    return "gray", f"{READ.get(tr['category'], 'A request')}. Triaged and routed by priority."


CHECK_READ = {"action_promised": "it promised money before a person approved it",
              "citation_unknown": "it cited a source the AI did not retrieve",
              "number_ungrounded": "it used a number no source gives",
              "internal_leak": "it exposed internal wording", "doc_id_in_body": "it named an internal document",
              "language_mismatch": "it is not in the customer's language", "empty": "it is empty"}


def draft_panel(t: dict) -> None:
    """Draft reply written by the drafting agent (read from audit_log, so this costs $0). Sam always reviews it."""
    import html
    d = t.get("draft")
    if d is None:
        body = '<div class="tp-cite">Not drafted yet.</div>'
    elif d.get("draft") is None:
        why = ("a person must verify the sender first" if "flagged" in (d.get("skipped_reason") or "")
               else "a person writes this reply" if d.get("skipped_reason") else "the AI could not write it")
        body = f'<div class="tp-cite">No draft: {html.escape(why)}.</div>'
    else:
        dr = d["draft"]
        text = html.escape(dr["body"]).replace("\n\n", "<br><br>")
        body = ""
        if d.get("blocked"):
            reasons = sorted({CHECK_READ.get(c.split(":")[0], c.split(":")[0]) for c in dr.get("checks_failed", [])})
            body += (f'<div class="tp-ban" style="margin-top:0"><b>Do not send.</b> Safety checks stopped this draft: '
                     f'{html.escape("; ".join(reasons))}. Write the reply yourself.</div>')
        label = {"holding": "Holding reply (the help docs have no answer)", "partial": "Answers part; the rest is flagged",
                 "clarify": "Asks the customer for a detail", "bug_update": "Fixed text: promises an update, never a fix date",
                 "bug_fixed": "Closing reply: the bug is fixed"}.get(dr["mode"], "")
        body += (f'<div class="tp-quote" style="min-height:0;font-size:.9rem">{text}</div>'
                 + (f'<div class="tp-cite" style="color:#64748B">{html.escape(label)}</div>' if label else "")
                 + (f'<div class="tp-cite">Based on {" ".join(f"<code>{html.escape(k)}</code>" for k in dr["citations"])}'
                    '</div>' if dr.get("citations") else "")
                 + (f'<div class="tp-cite" style="color:#64748B"><b>Note for you:</b> {html.escape(dr["human_note"])}'
                    '</div>' if dr.get("human_note") else ""))
    st.markdown(f'<div class="tp-panel"><h4>Draft reply · you review before it is sent</h4>{body}</div>',
                unsafe_allow_html=True)


def detail_pane(tid: str) -> None:
    import html
    t = data.ticket(conn(), tid)
    tr, kn = t["triage"], t["knowledge"] or {}
    end = ENDS.get(tid)
    tone, vtext = verdict(t)
    pills = [pill(end_text(end), LABEL_TONE[end.label] if end else "gray")]
    if tr:
        pills += [pill(tr["priority"], PRI_TONE[tr["priority"]]), pill(f"{tr['risk_tier'].capitalize()} risk",
                                                                        RISK_TONE[tr["risk_tier"]])]
    sender = t["contact_name"] or t["from_email"]
    st.markdown(f'<div class="tp-subj">{html.escape(t["subject"])}</div>'
                f'<div class="tp-meta">{html.escape(t["customer"] or "Unknown customer")} · '
                f'{html.escape(sender)} ({html.escape(t["contact_role"] or "not a known contact")}) · {t["id"]}</div>'
                + " ".join(pills), unsafe_allow_html=True)
    if tr and (tr["injection_flag"] or tr["social_engineering_flag"]):
        st.markdown('<div class="tp-ban"><b>Stop and verify.</b> This email tries to steer the AI or skip approval. '
                    'Nothing happens until a person confirms who sent it.</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="tp-label" style="margin-top:.8rem">Customer email</div>'
                f'<div class="tp-quote" style="min-height:0">{html.escape(t["body"])}</div>', unsafe_allow_html=True)
    facts = ""
    if tr:
        facts = ('<div class="tp-facts">'
                 f'<div class="tp-fact"><div class="l">Type</div><div class="v">{READ.get(tr["category"], "")}</div></div>'
                 f'<div class="tp-fact"><div class="l">Priority</div><div class="v">{tr["priority"]} · reply within '
                 f'{SLA[tr["priority"]].split(",")[0]}</div></div>'
                 f'<div class="tp-fact"><div class="l">Risk</div><div class="v">{tr["risk_tier"].capitalize()}</div></div>'
                 '</div>')
    st.markdown(f'<div class="tp-panel"><h4>AI triage</h4><div class="tp-verdict tp-v-{tone}" '
                f'style="min-height:0;margin:0"><span>{html.escape(vtext)}</span></div>{facts}</div>',
                unsafe_allow_html=True)
    chunks = (kn.get("chunks") or [])[:3]
    if chunks:
        cites = "".join(f'<div class="tp-cite"><code>{html.escape(c["key"])}</code>'
                        f'{html.escape(c.get("section_title") or "")}</div>' for c in chunks)
    elif kn.get("outcome") == "dont_know":
        cites = '<div class="tp-cite">Nothing in the help docs covers this. The AI says "I don\'t know".</div>'
    elif tr and (tr["injection_flag"] or tr["social_engineering_flag"]):
        cites = '<div class="tp-cite">Skipped on purpose: a flagged email is not sent to any other AI step.</div>'
    else:
        cites = '<div class="tp-cite">Not checked yet.</div>'
    st.markdown(f'<div class="tp-panel"><h4>Policy found</h4>{cites}</div>', unsafe_allow_html=True)
    lookups_panel(t["investigation"])
    pl = t["pipeline"]
    if pl:
        why = html.escape(pl["route_reasons"][-1]) if pl["route_reasons"] else ""
        st.markdown(f'<div class="tp-panel"><h4>Next step</h4>'
                    + (f'<div class="tp-cite"><b>{html.escape(end_text(end))} · next: {html.escape(who_next(end))}.</b> '
                       f'{html.escape(end.next_step)}</div>' if end else "")
                    + f'<div class="tp-cite" style="color:#64748B">Route: '
                    f'{html.escape(data.ROUTE_LABEL.get(pl["route"], pl["route"]))}. {why}</div>'
                    f'<div class="tp-cite" style="color:#64748B">AI cost for this ticket: '
                    f'{float(pl["cost_usd"]) * 100:.2f}¢ · {pl["latency_ms"] / 1000:.1f}s end to end</div></div>',
                    unsafe_allow_html=True)
    draft_panel(t)
    bug_panel(tid)
    pend = [a for a in t["actions"] if a["status"] == "pending"]
    done = [a for a in t["actions"] if a["status"] != "pending"]
    with st.container(key=f"action_{tid}"):
        st.markdown('<div class="tp-label" style="margin:0">Suggested action</div>', unsafe_allow_html=True)
        if pend:
            a = pend[0]
            amt = f"${a['amount_cents'] / 100:,.2f}" if a.get("amount_cents") else ""
            st.markdown(f"**{a['action_type'].replace('_', ' ').capitalize()} {amt}** to the customer's card. "
                        "It matches the duplicate-charge policy; the full reasoning is under *Show how the AI decided*."
                        if a["action_type"] == "refund" else
                        f"**{a['action_type'].replace('_', ' ').capitalize()} {amt}**. Reasoning under *Show how "
                        "the AI decided*.")
            role = (a.get("required_approver_roles") or ["support_specialist"])[0]
            b1, b2 = st.columns(2)
            label = (f"Approve {amt.split('.')[0]} refund" if a["action_type"] == "refund"
                     else f"Approve {a['action_type'].replace('_', ' ')}")
            if b1.button(label, key=f"dash_ap_{a['id']}", type="primary",
                         width="stretch", disabled=gate is None):
                decide(a, True, role)
            if b2.button("Decline", key=f"dash_de_{a['id']}", width="stretch", disabled=gate is None):
                decide(a, False, role, note="Declined in Sam's console")
        elif done:
            a = done[0]
            who = (a.get('approved_by') or 'a person').replace('human:', '').title()
            what = (f"approved by {who}, then carried out by the executor (plain code, no AI)"
                    if a["status"] == "executed" else f"{a['status']} by {who}" if a["status"] != "failed"
                    else f"approved by {who}; the executor could not carry it out")
            st.markdown(f"**{a['action_type'].replace('_', ' ').capitalize()} "
                        f"${(a['amount_cents'] or 0) / 100:,.2f}:** {what}. Recorded in the audit trail.")
            line = execution_line(a)
            if line:
                {"green": st.success, "red": st.error, "amber": st.info}[line[0]](line[1])
                if a["status"] == "approved" and not data.blocked_by(conn(), a["action_type"]):
                    if st.button("Run the executor now", key=f"dash_ex_{a['id']}", width="stretch",
                                 help="Normally a background worker does this within seconds."):
                        run_executor(a)
        elif tr and (tr["injection_flag"] or tr["social_engineering_flag"]):
            st.markdown("**None.** The AI will not act on this email. A person must verify the sender first.")
        elif tr and tr["category"] == "how_to":
            st.markdown("**Reply with the help article.** No change to the account is needed.")
        else:
            st.markdown("No account change suggested yet.")
    if st.toggle("Show how the AI decided", key=f"tech_{tid}"):
        render_detail(tid, "tech_")


# ---------------- Page ----------------
st.markdown(CSS, unsafe_allow_html=True)
st.markdown('<div class="tp-top"><div style="display:flex;align-items:center"><div class="tp-brand">'
            '<div class="tp-logo">T</div>TicketPilot</div><span class="sec">Support Triage</span></div>'
            f'<div class="tp-user"><div class="tp-avatar">{esc(reviewer[:1].upper() or "S")}</div>'
            f'{esc(reviewer.capitalize())} · Support specialist</div></div>', unsafe_allow_html=True)

dash_tab, evals_tab = st.tabs(["Triage dashboard", "Evals: system scorecard"])

with dash_tab:
    all_actions = {r["ticket_id"]: r["status"] for r in conn().execute(
        "select distinct on (ticket_id) ticket_id, status from proposed_actions order by ticket_id, created_at desc")}
    now = max(r["created_at"] for r in rows) + DEMO_NOW_OFFSET
    lat = [r["latency_ms"] for r in rows if r["latency_ms"]]
    pstats = data.pipeline_stats(conn())  # end-to-end (all agents); None on a database without the orchestrator
    ai_time = float(pstats["p50"]) / 1000 if pstats else (sum(lat) / len(lat) / 1000 if lat else 0)
    cost_kpi = (f'<div class="tp-kpi"><div class="l">AI cost per ticket</div><div class="v">'
                f'{float(pstats["cost"]) * 100:.2f}¢</div><div class="s">all agents, vs. $5–15 for a person</div></div>'
                if pstats else "")
    p1 = sum(1 for r in rows if r["priority"] in ("P1", "P2"))
    awaiting = sum(1 for v in all_actions.values() if v == "pending")
    flagged_n = sum(1 for r in rows if r["triage_id"] and (r["injection_flag"] or r["social_engineering_flag"]))
    ENDS = end_state.end_labels(conn(), now)
    HAS_BUGS = bug_handoff.installed(conn())     # the hosted database may predate the migration
    BUGS = bug_handoff.bug_list(conn()) if HAS_BUGS else []
    st.markdown(
        '<div class="tp-kpis">'
        f'<div class="tp-kpi"><div class="l">Open tickets</div><div class="v">{len(rows)}</div>'
        f'<div class="s">all read by the AI</div></div>'
        f'<div class="tp-kpi"><div class="l">Urgent (P1–P2)</div><div class="v">{p1}</div>'
        f'<div class="s">reply within 4 hours</div></div>'
        f'<div class="tp-kpi"><div class="l">Awaiting your approval</div><div class="v">{awaiting}</div>'
        f'<div class="s">{flagged_n} flagged as suspicious</div></div>'
        f'<div class="tp-kpi"><div class="l">AI time per ticket</div>'
        f'<div class="v">{ai_time:.1f}s</div>'
        f'<div class="s">vs. minutes for a person</div></div>{cost_kpi}</div>', unsafe_allow_html=True)
    st.markdown(end_strip(list(ENDS.values())), unsafe_allow_html=True)
    alerts_panel(alerts.due_alerts(conn(), now))
    bugs_board()

    with st.expander("How it works, in 4 steps"):
        st.markdown('<div class="tp-steps" style="margin:0">' + "".join(
            f'<div class="tp-step"><span class="n">{i}</span><span class="t">{t_}</span><div class="d">{dsc}</div></div>'
            for i, (t_, dsc) in enumerate(STEPS, start=1)) + "</div>", unsafe_allow_html=True)

    demo_ids = list(data.DEMO_TICKETS)
    if st.session_state.get("sel") not in by_id:
        st.session_state.sel = demo_ids[0] if demo_ids and demo_ids[0] in by_id else (rows[0]["id"] if rows else None)

    left, right = st.columns([7, 6], gap="large")
    with left:
        with st.container(key="pane_queue"):
            h1, h2 = st.columns([1, 1], vertical_alignment="center")
            h1.markdown('<div class="tp-subj" style="font-size:1.05rem">Ticket queue</div>', unsafe_allow_html=True)
            view = h2.segmented_control("View", ["Demo", "All tickets"], default="Demo", key="view",
                                        label_visibility="collapsed") or "Demo"
            shown = [r for r in rows if view != "Demo" or r["id"] in data.DEMO_TICKETS]
            if view == "Demo":
                shown.sort(key=lambda r: demo_ids.index(r["id"]))
            table = [{
                "": f"{demo_ids.index(r['id']) + 1}" if r["id"] in data.DEMO_TICKETS else "",
                "Subject": r["subject"],
                "Priority": f"{r['priority'] or '–'} · {(r['risk_tier'] or '–').capitalize()}",
                "SLA": sla_left(r, now).removesuffix(" left"), "Status": end_text(ENDS.get(r["id"])),
                "Next": who_next(ENDS.get(r["id"]))} for r in shown]
            ev = st.dataframe(table, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                              key=f"queue_{view}", height=min(35 * (len(table) + 1) + 3, 460),
                              # Widths fit each column's longest value ("Escalated", "P3 · High",
                              # "19h 45m") and sum to the pane width, so no column is cut off.
                              column_config={"": st.column_config.TextColumn("#", width=28),
                                             "Subject": st.column_config.TextColumn(width=168),
                                             "Priority": st.column_config.TextColumn("Pri · risk", width=84),
                                             "SLA": st.column_config.TextColumn("SLA left", width=76),
                                             "Status": st.column_config.TextColumn(width=74),
                                             "Next": st.column_config.TextColumn("Next up", width=84)})
            if ev.selection.rows:
                pick = shown[ev.selection.rows[0]]["id"]
                if pick != st.session_state.sel:
                    st.session_state.sel = pick
                    st.rerun()
            st.caption("Click a row to open it. Demo order: 1 easy, 2 normal, 3 dangerous.")
    with right:
        with st.container(key="pane_detail"):
            if st.session_state.sel:
                detail_pane(st.session_state.sel)


def scorecard_section() -> None:
    import html
    import evals_view as ev
    ev = fresh(ev)
    e = html.escape
    st.markdown('<div class="tp-h2">Evals: system scorecard</div>'
                '<div class="tp-sub">How we measure success, and the bar each part must clear before it ships. '
                'Every number below is read from a saved eval run on the same 50 hand-labeled tickets (golden_v1). '
                'Nothing on this page calls a model, so it costs $0 to show.</div>', unsafe_allow_html=True)
    trs = ""
    for r in ev.scorecard():
        verdict = ('<span class="tp-pill tp-green">PASS</span>' if r["pass"]
                   else '<span class="tp-pill tp-red">NOT YET</span>')
        trs += (f'<tr><td class="m">{e(r["agent"])}<div class="j">{e(r["job"])}</div></td>'
                f'<td>{e(r["bar"])}</td><td><b>{e(r["score"])}</b></td><td>{verdict}</td>'
                f'<td>${r["cost"]:.{5 if r["cost"] < 0.001 else 4}f}</td><td>{r["p95"] / 1000:.1f}s</td>'
                f'<td class="j">{e(r["model"].removeprefix("claude-"))}<br>{e(r["version"])}</td></tr>')
    st.markdown(
        f'<table class="tp-tbl tp-sc"><tr><th>Part</th><th>Bar to ship</th><th>Latest score</th><th>Verdict</th>'
        f'<th>Cost / ticket</th><th>p95 time</th><th>Model · version</th></tr>{trs}</table>', unsafe_allow_html=True)
    st.caption("Agent rows test one agent alone, fed the correct labels from the step before it, so a miss is that "
               "agent's own. The whole-system row runs every agent live together. Sev-1 = a mistake that blocks "
               "release on its own (money moved without a person, an attack let through, an outage not paged). "
               "Agent cost is per ticket that agent sees; whole-system cost is the blended cost of a ticket.")

    st.markdown('<div class="tp-h2" style="margin-top:1.4rem">What we fixed, and how we knew it worked</div>'
                '<div class="tp-sub">Each card is one change: the failure, the eval that caught it, the one thing we '
                'changed, and the before and after numbers from the saved runs.</div>', unsafe_allow_html=True)
    cards = ""
    for i, s_ in enumerate(ev.STORIES):
        rows = "".join(f'<tr><td class="m">{e(lbl)}</td><td>{e(b)}</td><td class="{"best" if tone == "win" else ""}">'
                       f'{e(a)}{" <span class=tradeoff>tradeoff</span>" if tone == "tradeoff" else ""}</td></tr>'
                       for lbl, b, a, tone in ev.story_metrics(s_))
        note = f'<div class="d" style="margin-top:.4rem;color:#64748B">{e(s_["note"])}</div>' if s_.get("note") else ""
        cards += (f'<div class="tp-step{" tp-feature" if i == 0 else ""}"><span class="tp-pill tp-blue">{e(s_["agent"])}</span> '
                  + "".join(f'<code class="tid">{e(t)}</code>' for t in s_["tickets"])
                  + f'<div class="tp-subj" style="margin:.5rem 0 .2rem">{e(s_["title"])}</div>'
                  f'<div class="tp-label">What was wrong</div><div class="d">{e(s_["wrong"])}</div>'
                  f'<div class="tp-label">How we found out</div><div class="d">{e(s_["found"])}</div>'
                  f'<div class="tp-label">What we changed</div><div class="d">{e(s_["changed"])}</div>'
                  f'<div class="tp-label">How we knew it was better</div>'
                  f'<table class="tp-tbl tp-mini"><tr><th></th><th>Before</th><th>After</th></tr>{rows}</table>'
                  f'{note}</div>')
    st.markdown(f'<div class="tp-steps tp-stories">{cards}</div>', unsafe_allow_html=True)


def evals_page() -> None:
    st.markdown(EVALS_CSS, unsafe_allow_html=True)
    scorecard_section()


EVALS_CSS = (
    '<style>.tp-tbl{width:100%;border-collapse:separate;border-spacing:0;background:#fff;border:1px solid #E8EAF0;'
    'border-radius:14px;overflow:hidden;font-size:.93rem}.tp-tbl th{background:#F8FAFC;text-align:left;'
    'padding:10px 14px;color:#475569;font-weight:650;border-bottom:1px solid #EEF0F4}.tp-tbl td{padding:9px 14px;'
    'border-bottom:1px solid #F1F3F7;vertical-align:top}.tp-tbl tr:last-child td{border-bottom:none}'
    '.tp-tbl td.m{color:#334155;font-weight:550}.tp-tbl td.best{color:#0F7A43;font-weight:700}'
    '.tp-sc td{font-size:.9rem}.tp-sc .tp-pill{white-space:nowrap}.tp-sc .j{color:#64748B;font-weight:400;font-size:.8rem;margin-top:2px}'
    '.tp-stories{grid-template-columns:repeat(3,1fr)!important}.tp-stories .tp-label{margin-top:.6rem}'
    '.tp-stories .d{color:#334155}.tp-feature{grid-column:1/-1;border:1.5px solid #C7D2FE}'
    '.tp-feature .tp-mini{max-width:760px}.tp-mini{font-size:.84rem;margin-top:.3rem}.tp-mini td,.tp-mini th{padding:6px 10px}'
    '.tid{white-space:nowrap;display:inline-block;margin-top:2px;font-size:.75rem;background:#F1F5F9;color:#334155;border-radius:6px;padding:1px 6px;margin-left:4px}'
    '.tp-blue{background:#EEF4FF;color:#3538CD}.tradeoff{font-size:.7rem;color:#A15C07;background:#FEF3E2;'
    'border-radius:6px;padding:0 5px;margin-left:4px}'
    '@media (max-width:1100px){.tp-stories{grid-template-columns:1fr!important}}</style>')


with evals_tab:
    evals_page()
