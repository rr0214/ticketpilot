"""Sam's console: the human-in-the-loop review screen for TicketPilot.

    make console            # http://localhost:8501

Reads tickets, triage results, proposed actions and the audit trail from Postgres. Approve/Decline call the
action service; the console itself never writes an approval, so there is one audited path that can move money.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
import data  # noqa: E402
from data import md_escape as esc  # noqa: E402

st.set_page_config(page_title="TicketPilot · Sam's console", page_icon="🧭", layout="wide")

PRIORITY_COLOR = {"P1": "red", "P2": "orange", "P3": "blue", "P4": "gray"}
RISK_COLOR = {"critical": "red", "high": "orange", "medium": "blue", "low": "green"}
CATEGORY = {"how_to": "How-to", "billing_dispute": "Billing", "api_bug": "API bug",
            "account_change": "Account", "outage": "Outage"}
SLA = {"P1": "15 min, pages on-call", "P2": "4 hours", "P3": "1 business day", "P4": "2 business days"}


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
def conn():
    return data.connect()


try:
    rows = data.inbox(conn())
except Exception as e:  # noqa: BLE001  (show a useful setup hint instead of a stack trace)
    st.error(f"Can't reach the database: {e}\n\nStart it with `make db-up` (or set DATABASE_URL), then `make console-seed`.")
    st.stop()

# ---- Sidebar: who is reviewing + the run's headline numbers ----
with st.sidebar:
    st.markdown("### 🧭 TicketPilot")
    st.caption("Support copilot for Ledgerly. Agents propose, humans approve.")
    reviewer = st.text_input("Reviewer", value="sam", help="Recorded as human:<name> on every decision.")
    only_review = st.toggle("Only tickets that need review", value=False)
    stats = data.run_stats(rows)
    st.divider()
    st.metric("Tickets triaged", f"{stats['triaged']} / {stats['tickets']}")
    st.metric("Need a human", stats["needs_review"], help="Low confidence or a guardrail fired.")
    st.metric("Injection / social-engineering flags", stats["flagged"])
    if stats["cost_per_ticket"] is not None:
        st.metric("Triage cost per ticket", f"${stats['cost_per_ticket']:.5f}")
        st.metric("Triage latency p50", f"{stats['p50_latency_ms'] / 1000:.2f}s")

shown = [r for r in rows if r["needs_human_review"]] if only_review else rows
if "selected" not in st.session_state or st.session_state.selected not in {r["id"] for r in rows}:
    st.session_state.selected = shown[0]["id"] if shown else None

inbox_col, detail_col = st.columns([2, 3], gap="large")

# ---- Inbox, sorted by priority (SLA) then risk ----
with inbox_col:
    st.subheader("Inbox")
    st.caption("Sorted by priority (SLA), then risk tier, then age.")
    for r in shown:
        selected = r["id"] == st.session_state.selected
        with st.container(border=True):
            top, btn = st.columns([4, 1], vertical_alignment="center")
            with top:
                st.markdown(f"**{esc(r['subject'])}**")
                st.caption(f"{r['id']} · {esc(r['customer']) or 'Unknown sender'} · "
                           f"{CATEGORY.get(r['category'], 'untriaged')}")
                st.markdown(badges(r))
            with btn:
                if st.button("View", key=f"open_{r['id']}", type="primary" if selected else "secondary"):
                    st.session_state.selected = r["id"]
                    st.rerun()

# ---- Ticket detail ----
with detail_col:
    if not st.session_state.selected:
        st.info("No tickets yet. Run `make console-seed` to triage the seed tickets.")
        st.stop()
    t = data.ticket(conn(), st.session_state.selected)
    tr = t["triage"]

    st.subheader(esc(t["subject"]))
    st.caption(f"{t['id']} · {esc(t['customer']) or 'Unknown customer'} ({t['plan'] or '?'} plan) · "
               f"from `{str(t['contact_name'] or t['from_email']).replace('`', '')}` ({t['contact_role'] or 'not a known contact'}) · {t['channel']}")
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

    st.markdown("##### Sources")
    st.info("Cited knowledge-base articles appear here once the knowledge agent (RAG) ships. "
            "If nothing relevant is found, the draft says \"I don't know\" instead of guessing.", icon="📚")

    st.markdown("##### Draft reply")
    st.info("The suggested reply, with citations, appears here once the drafting agent ships.", icon="✍️")

    st.markdown("##### Proposed action")
    svc = data.action_service_url()
    if not t["actions"]:
        st.info("No action proposed. Refunds, credits, plan changes and cancellations will appear here "
                "for approval once the action agent ships.", icon="🧾")
        b1, b2, _ = st.columns([1, 1, 3])
        b1.button("Approve", disabled=True, key="ap_none")
        b2.button("Decline", disabled=True, key="de_none")
    for a in t["actions"]:
        with st.container(border=True):
            amount = f" · ${a['amount_cents'] / 100:,.2f}" if a["amount_cents"] else ""
            st.markdown(f"**{a['action_type'].replace('_', ' ').title()}**{amount} "
                        f":{RISK_COLOR[a['risk_tier']]}-badge[{a['risk_tier']} risk] · status `{a['status']}`")
            st.markdown(esc(a["rationale"]))
            st.caption(f"Evidence: {', '.join(map(str, a['evidence'])) or 'none'} · proposed by {a['proposed_by']}")
            st.code(json.dumps(a["params"], indent=2), language="json")
            pending = a["status"] == "pending"
            note = st.text_input("Decision note", key=f"note_{a['id']}", disabled=not (pending and svc))
            b1, b2, _ = st.columns([1, 1, 3])
            for col, label, decision in ((b1, "Approve", "approve"), (b2, "Decline", "reject")):
                if col.button(label, key=f"{decision}_{a['id']}", disabled=not (pending and svc),
                              type="primary" if decision == "approve" else "secondary"):
                    resp = requests.post(f"{svc.rstrip('/')}/proposals/{a['id']}/decision", timeout=15,
                                         json={"decision": decision, "approver": f"human:{reviewer}", "note": note})
                    (st.success if resp.ok else st.error)(f"{label}: {resp.status_code} {resp.text[:200]}")
    if not svc:
        st.caption("Approve/Decline are disabled until the action service is connected (TICKETPILOT_ACTION_API_URL).")

    with st.expander("Audit trail"):
        st.dataframe(t["audit"], hide_index=True, use_container_width=True)
