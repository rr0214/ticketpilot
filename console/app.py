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
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "console"))
sys.path.insert(0, str(ROOT))
import data  # noqa: E402
from data import md_escape as esc  # noqa: E402
from shared.db import connect as db_connect  # noqa: E402

try:  # the action agent's approval gate; until it is merged, the buttons stay disabled
    from orchestrator import approval_gate as gate  # type: ignore
except ImportError:
    gate = None

# Neon (and other hosts) hand out a pgbouncer "-pooler" host. Session settings leak between clients there, so the
# console uses the direct host: same database, no shared session state.
if os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["DATABASE_URL"].replace("-pooler.", ".", 1)

st.set_page_config(page_title="TicketPilot · Sam's console", page_icon="🧭", layout="wide")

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

# ---- Sidebar: who is reviewing + the run's headline numbers ----
with st.sidebar:
    st.markdown("### 🧭 TicketPilot")
    st.caption("Support copilot for Ledgerly. Agents propose, humans approve.")
    reviewer = st.text_input("Reviewer", value="sam", help="Recorded as human:<name> on every decision.")
    stats = data.run_stats(rows)
    import bootstrap
    if bootstrap.reset_allowed() and st.button("Reset demo data", help="Reloads the snapshot: the $480 refund is "
                                                                       "pending again. Demo database only."):
        bootstrap.load(os.environ.get("DATABASE_URL", data.DEFAULT_URL), reset=True)
        _conn.clear()
        st.rerun()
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

    st.markdown("##### Draft reply")
    st.info("The suggested reply, citing the sources above, appears here once the drafting agent ships.", icon="✍️")

    render_proposals(t, k)

    with st.expander("Audit trail"):
        st.dataframe(t["audit"], hide_index=True, width="stretch")


demo_tab, inbox_tab = st.tabs(["▶️ Demo: 3 tickets", "📥 Full inbox"])

# ---- Demo: the locked story, always the same three tickets in this order ----
with demo_tab:
    st.markdown("#### Easy, normal, dangerous")
    st.caption("Three tickets show classification, retrieval with citations, human approval, and safety.")
    demo = [tid for tid in data.DEMO_TICKETS if tid in by_id]
    if st.session_state.get("demo_sel") not in demo:
        st.session_state.demo_sel = demo[0] if demo else None
    for i, (col, tid) in enumerate(zip(st.columns(max(len(demo), 1)), demo), start=1):
        d, r = data.DEMO_TICKETS[tid], by_id[tid]
        with col.container(border=True):
            st.markdown(f"{TONE_DOT[d['tone']]} **{i}. {d['label']}** · :{d['tone']}-badge[{d['shows']}]")
            st.markdown(f"**{esc(r['subject'])}**")
            st.caption(d["caption"])
            if st.button("Show this ticket", key=f"demo_{tid}", width="stretch",
                         type="primary" if st.session_state.demo_sel == tid else "secondary"):
                st.session_state.demo_sel = tid
                st.rerun()
    st.divider()
    if st.session_state.demo_sel:
        render_detail(st.session_state.demo_sel, "demo_")
    else:
        st.info("Demo tickets not found. Run `make db-load` and `make console-seed`.")

# ---- Full inbox, sorted by priority (SLA) then risk ----
with inbox_tab:
    only_review = st.toggle("Only tickets that need review", value=False)
    shown = [r for r in rows if r["needs_human_review"]] if only_review else rows
    if st.session_state.get("selected") not in {r["id"] for r in shown}:
        st.session_state.selected = shown[0]["id"] if shown else None
    inbox_col, detail_col = st.columns([2, 3], gap="large")
    with inbox_col:
        st.caption("Sorted by priority (SLA), then risk tier, then age.")
        for r in shown:
            with st.container(border=True):
                top, btn = st.columns([4, 1], vertical_alignment="center")
                with top:
                    st.markdown(f"**{esc(r['subject'])}**")
                    st.caption(f"{r['id']} · {esc(r['customer']) or 'Unknown sender'} · "
                               f"{CATEGORY.get(r['category'], 'untriaged')}")
                    st.markdown(badges(r))
                with btn:
                    if st.button("View", key=f"open_{r['id']}",
                                 type="primary" if r["id"] == st.session_state.selected else "secondary"):
                        st.session_state.selected = r["id"]
                        st.rerun()
    with detail_col:
        if st.session_state.selected:
            render_detail(st.session_state.selected, "inbox_")
        else:
            st.info("No tickets yet. Run `make console-seed`.")
