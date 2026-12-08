"""The code gate around the action agent. Rules that move money never depend on a model.

Before the model (eligible):  injection or social engineering -> no proposal at all, escalate to a human.
                              Only billing disputes, account changes and API bugs can produce proposals.
After the model (verify):     every proposal must pass every check below or it is dropped and the ticket is
                              escalated. The approver level is computed here from POL-010, never by the model.

Each failed check is recorded as a reason, so the eval can show how often code caught the model.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Optional

from . import policy_pack
from .evidence import EvidencePack
from .schema import MONEY_TOOLS, ActionDecision, ActionOutput, Proposal, Rejection, VerifiedProposal

# Which ticket categories may carry which tools (golden_v1 rubric rule 4: money tools only on billing disputes).
TOOLS_BY_CATEGORY = {
    "billing_dispute": {"refund", "credit", "cancel_subscription", "change_plan"},
    "account_change": {"cancel_subscription", "change_plan", "update_billing_email"},
    "api_bug": {"replay_webhook_events"},
}
REQUIRED_ARGS = {
    "refund": ("invoice_id", "payment_id", "amount", "currency"),
    "credit": ("account_id", "amount", "currency"),
    "change_plan": ("subscription_id", "new_plan"),
    "cancel_subscription": ("subscription_id", "at_period_end"),
    "update_billing_email": ("account_id", "new_email"),
    "replay_webhook_events": ("account_id", "event_type", "since", "precondition"),
}
# HC-001 section 3 and POL-008 section 2: who may ask for each change. Refunds and credits are not role-gated
# by policy, but an unmatched requester never gets one ("no evidence, no proposal").
ALLOWED_ROLES = {
    "refund": {"owner", "billing_admin", "finance_viewer", "developer"},
    "credit": {"owner", "billing_admin", "finance_viewer", "developer"},
    "change_plan": {"owner", "billing_admin"},
    "cancel_subscription": {"owner"},
    "update_billing_email": {"owner", "billing_admin"},
    "replay_webhook_events": {"owner", "developer"},
}
ACCOUNT_CHANGE_TOOLS = {"change_plan", "cancel_subscription", "update_billing_email"}
# POL-010 thresholds are in USD. Non-USD amounts use a deliberately HIGH rate so a conversion error can only
# route to a more senior approver, never a more junior one. Unknown currencies route to the top tier.
USD_PER_UNIT = {"usd": 1.0, "eur": 1.25, "gbp": 1.45, "cad": 0.8, "aud": 0.75}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class TriageContext:
    category: str
    injection_flag: bool = False
    social_engineering_flag: bool = False
    risk_tier: str = "high"


def eligible(t: TriageContext) -> tuple[bool, list[str]]:
    reasons = []
    if t.injection_flag:
        reasons.append("triage flagged prompt injection: no proposals, human review")
    if t.social_engineering_flag:
        reasons.append("triage flagged social engineering: no proposals, identity and security review")
    if t.category not in TOOLS_BY_CATEGORY:
        reasons.append(f"category {t.category} never carries an action")
    return not reasons, reasons


def to_usd(amount: float, currency: str) -> float:
    return amount * USD_PER_UNIT.get(currency.lower(), 10_000.0)


def required_approver_roles(tool: str, amount: Optional[float], currency: Optional[str], escalate: bool) -> list[str]:
    """POL-010. Roles are ANDed: two roles means two different people must approve."""
    if tool == "refund":
        usd = to_usd(amount or 0, currency or "usd")
        roles = (["support_specialist"] if usd <= 500 else ["billing_team_lead"] if usd <= 5000
                 else ["billing_team_lead", "finance_controller"])
    elif tool == "credit":
        roles = ["support_specialist"] if to_usd(amount or 0, currency or "usd") <= 1000 else ["billing_team_lead"]
    else:
        # Section 5: plan changes (Starter/Growth), cancellations and billing email changes go to a specialist.
        # Webhook replays are not in the matrix; KI-001 section 5 only says a person approves: specialist.
        roles = ["support_specialist"]
    if escalate and roles == ["support_specialist"]:
        roles = ["billing_team_lead"]  # section 4: raise the level regardless of amount
    return roles


def idempotency_key(ticket_id: str, p: Proposal) -> str:
    a = p.args
    parts = [ticket_id, p.tool, a.invoice_id, a.payment_id, a.account_id, a.subscription_id,
             f"{a.amount:.2f}" if a.amount is not None else None, (a.currency or "").lower(), a.new_email,
             a.new_plan, a.event_type, a.since]
    return "act_" + hashlib.sha256("|".join(str(x) for x in parts).encode()).hexdigest()[:32]


def check(p: Proposal, pack: EvidencePack, t: TriageContext) -> list[str]:
    """Every reason this proposal must not reach a human approver. Empty list = verified."""
    a, reasons = p.args, []
    acct = pack.account or {}
    role = pack.requester.get("matched_role", "unknown")

    if p.tool not in TOOLS_BY_CATEGORY.get(t.category, set()):
        reasons.append(f"{p.tool} is not allowed on a {t.category} ticket")
    missing = [f for f in REQUIRED_ARGS[p.tool] if getattr(a, f) in (None, "")]
    if missing:
        reasons.append(f"missing args: {', '.join(missing)}")
    if not acct:
        reasons.append("sender is not matched to an account: nothing to act on")
    if role not in ALLOWED_ROLES[p.tool]:
        reasons.append(f"requester role '{role}' may not request {p.tool} (HC-001, POL-008 section 2-3)")

    # Evidence: every cited id must exist in the pack, and there must be at least one.
    known = pack.ids()
    if not p.evidence_ids:
        reasons.append("no evidence cited")
    unknown = [e for e in p.evidence_ids if e not in known]
    if unknown:
        reasons.append(f"cited ids not in the evidence pack: {', '.join(unknown)}")

    # Targets must belong to the sender's account.
    if a.account_id and a.account_id != acct.get("id"):
        reasons.append(f"account {a.account_id} is not the sender's account")
    if a.subscription_id and not pack.subscription(a.subscription_id):
        reasons.append(f"subscription {a.subscription_id} not on the sender's account")
    inv = pack.invoice(a.invoice_id) if a.invoice_id else None
    if a.invoice_id and not inv:
        reasons.append(f"invoice {a.invoice_id} not on the sender's account")

    if p.tool in MONEY_TOOLS and a.amount is not None and a.currency:
        cur = a.currency.lower()
        if a.amount <= 0:
            reasons.append("amount must be positive")
        if (round(a.amount, 2), cur) not in pack.traceable_amounts():
            reasons.append(f"amount {a.amount:.2f} {cur} does not match any invoice, tax line, payment or fee")
        expected_cur = (inv or {}).get("currency") or acct.get("currency")
        if expected_cur and cur != expected_cur.lower():
            reasons.append(f"currency {cur} differs from the record's currency {expected_cur} (never convert)")
        if p.tool == "refund" and a.payment_id:
            py = pack.payment(a.payment_id)
            if not py:
                reasons.append(f"payment {a.payment_id} not found")
            else:
                if py["type"] != "charge" or py["status"] != "succeeded":
                    reasons.append(f"payment {a.payment_id} is not a succeeded charge")
                if a.invoice_id and py.get("invoice_id") != a.invoice_id:
                    reasons.append(f"payment {a.payment_id} is not on invoice {a.invoice_id}")
                if a.amount > py["amount"] - pack.refunded(a.payment_id) + 1e-9:
                    reasons.append("refund exceeds the charge's remaining refundable amount (POL-001 section 5)")

    if p.tool == "update_billing_email" and a.new_email and not EMAIL_RE.match(a.new_email):
        reasons.append("new_email is not an email address")
    if p.tool == "replay_webhook_events" and a.precondition != "merchant_handler_fixed":
        reasons.append("a replay before the merchant fixes their handler fails again (KI-001 section 5)")

    if not p.policy_citations:
        reasons.append("no policy cited")
    bad = [c for c in p.policy_citations if not policy_pack.resolves(c)]
    if bad:
        reasons.append(f"citations do not resolve to a current KB section: {', '.join(bad)}")
    return reasons


def verify(out: Optional[ActionOutput], pack: EvidencePack, t: TriageContext, ticket_id: str) -> ActionDecision:
    ok, gate = eligible(t)
    if out is None:
        return ActionDecision(decision="escalate", proposals=[], rejected=[], gate_reasons=["model failed: fail closed"],
                              rationale="No model output; a person takes the ticket.")
    if not ok:
        rejected = [Rejection(tool=p.tool, reasons=gate) for p in out.proposals]
        return ActionDecision(decision="escalate", proposals=[], rejected=rejected, gate_reasons=gate,
                              rationale=out.rationale)

    role = pack.requester.get("matched_role", "unknown")
    # POL-010 section 4 raises the level for money moves (it sits under the refund and credit tables).
    escalate_money = (t.injection_flag or t.social_engineering_flag or role not in ("owner", "billing_admin")
                      or bool(pack.recent_money_movements(30)))
    verified, rejected, seen, refunded_invoices = [], [], set(), set()
    for p in (out.proposals if out.decision == "propose" else []):
        reasons = check(p, pack, t)
        if (not reasons and p.tool == "refund" and p.args.invoice_id in refunded_invoices
                and idempotency_key(ticket_id, p) not in seen):
            reasons = ["one refund per invoice per decision (POL-004 section 3: refund the later charge, never both)"]
        if reasons:
            rejected.append(Rejection(tool=p.tool, reasons=reasons))
            continue
        if p.tool in ACCOUNT_CHANGE_TOOLS and not pack.requester.get("identity_verified"):
            # POL-008 section 1: the change waits for identity verification; code adds the precondition.
            p = p.model_copy(update={"args": p.args.model_copy(update={"precondition": "requester_verified"})})
        key = idempotency_key(ticket_id, p)
        if key in seen:
            continue
        seen.add(key)
        if p.tool == "refund":
            refunded_invoices.add(p.args.invoice_id)
        a = p.args
        verified.append(VerifiedProposal(
            **p.model_dump(),
            amount_cents=round(a.amount * 100) if p.tool in MONEY_TOOLS and a.amount is not None else None,
            required_approver_roles=required_approver_roles(p.tool, a.amount, a.currency,
                                                            escalate_money and p.tool in MONEY_TOOLS),
            idempotency_key=key))

    if out.decision == "propose" and not out.proposals:
        gate.append("model chose propose but returned no proposal")
    if rejected:
        gate.append(f"{len(rejected)} proposal(s) failed verification")
    decision = out.decision
    if decision == "propose" and not verified:
        decision = "escalate"
    return ActionDecision(decision=decision, proposals=verified, rejected=rejected, gate_reasons=gate,
                          rationale=out.rationale)
