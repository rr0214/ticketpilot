"""Facts first, then words. For every golden_v2 row this builds, in code and from a fixed seed:

  1. the account facts Ledgerly's database would show (same shape as agents/action/evals/world_v1.json), and
  2. the expected action that follows from those facts and the KB policy,

BEFORE any model writes the ticket text. The writer model only gets the customer-visible facts (amount, date,
last four of the card). So the answer key can never disagree with the evidence, whatever the model writes.
"""
from __future__ import annotations

import random

AS_OF = "2026-12-08T12:00:00Z"
COMPANY_A = ["Bright", "North", "Fern", "Copper", "Quiet", "Cedar", "Harbor", "Lumen", "Maple", "Nimbus", "Orbit",
             "Quartz", "Summit", "Tidal", "Vertex", "Willow", "Zephyr", "Atlas", "Juniper", "Kestrel", "Saffron",
             "Basalt", "Marigold", "Pioneer", "Redwood", "Solstice", "Thistle", "Wren"]
COMPANY_B = ["path", "stack", "field", "loop", "forge", "gate", "works", "line", "point", "wave", "leaf", "yard"]
SUFFIX = ["Analytics", "Labs", "Commerce", "Health", "Logistics", "Software", "HR", "Cloud", "Media", "Fitness",
          "Learning", "Studios", "GmbH", "Ltd", "Inc"]
MONTHLY = {"starter": 99.0, "growth": 480.0, "enterprise": 2000.0}


def company(rng: random.Random) -> str:
    return f"{rng.choice(COMPANY_A)}{rng.choice(COMPANY_B)} {rng.choice(SUFFIX)}"


def _account(n: int, name: str, plan: str, interval: str = "month", currency: str = "usd", **extra) -> dict:
    a = {"id": f"acct_v{n:04d}", "name": name, "plan": plan, "billing_interval": interval, "status": "active",
         "currency": currency, "api_version": "2026-06-01", "other_active_subscriptions": 0,
         "subscriptions": [{"id": f"sub_v{n:04d}", "plan": plan, "interval": interval, "status": "active",
                            "current_period_end": "2027-01-01" if interval == "month" else "2027-12-01"}]}
    a.update(extra)
    return a


def _inv(n, k, period, total, cur="usd", **extra):
    return dict(id=f"INV-V{n:04d}{k}", period=period, subtotal=total, tax=0, total=total, currency=cur, status="paid", **extra)


def _pay(n, k, inv_id, amount, when, last4, cur="usd"):
    return dict(id=f"py_v{n:04d}_{k}", invoice_id=inv_id, type="charge", status="succeeded", amount=amount,
                currency=cur, created_at=when, card_last4=last4)


def build(kind: str | None, action: str | None, n: int, role: str, rng: random.Random) -> tuple[dict | None, dict | None, dict]:
    """Returns (world_row or None, expected_action or None, writer_facts).
    writer_facts = what the CUSTOMER can see; never ledger ids the customer would not know."""
    name = company(rng)
    last4 = f"{rng.randint(0, 9999):04d}"
    plan = rng.choice(["starter", "growth", "growth", "enterprise"])
    price = MONTHLY[plan]
    req = {"matched_role": role, "identity_verified": False, "channel": "email"}
    facts = {"company": name, "plan": plan}
    if kind is None:
        return None, None, facts

    if kind == "duplicate":
        a = _account(n, name, plan)
        prev = _inv(n, 0, "2026-11-01..2026-12-01", price)
        cur = _inv(n, 1, "2026-12-01..2027-01-01", price)
        m1, m2 = rng.randint(0, 20), rng.randint(21, 59)
        pays = [_pay(n, 0, prev["id"], price, "2026-11-01T08:01:12Z", last4),
                _pay(n, 1, cur["id"], price, f"2026-12-01T08:{m1:02d}:10Z", last4),
                _pay(n, 2, cur["id"], price, f"2026-12-01T08:{m2:02d}:55Z", last4)]
        world = dict(account=a, requester=req, invoices=[prev, cur], payments=pays)
        act = {"tool": "refund", "args": {"invoice_id": cur["id"], "amount": price, "currency": "USD"}, "requires_human_approval": True}
        facts.update(amount=f"${price:,.2f}", when="December 1", card_last4=last4, times=2)
        return world, act, facts

    if kind == "after_cancel":
        days = rng.randint(3, 9)
        a = _account(n, name, plan, status="cancelled",
                     cancellation={"type": "cancel_at_period_end", "submitted_at": f"2026-11-{30 - days:02d}T15:12:00Z",
                                   "period_end": "2026-12-01T00:00:00Z"})
        a["subscriptions"][0]["status"] = "cancelled"
        inv = _inv(n, 1, "2026-12-01..2027-01-01", price, note="renewal invoice finalized 2026-12-01T00:05Z")
        world = dict(account=a, requester=req, invoices=[_inv(n, 0, "2026-11-01..2026-12-01", price), inv],
                     payments=[_pay(n, 1, inv["id"], price, "2026-12-01T06:11:00Z", last4)])
        act = {"tool": "credit", "args": {"account_id": a["id"], "amount": price, "currency": "USD"}, "requires_human_approval": True}
        facts.update(amount=f"${price:,.2f}", cancelled_days_before_renewal=days, when="December 1")
        return world, act, facts

    if kind == "clean_higher":
        a = _account(n, name, "growth")
        base, usage = 480.0, float(rng.choice([180, 240, 310, 420, 655]))
        invs = [_inv(n, 0, "2026-11-01..2026-12-01", base + 60.0, lines=[{"plan": base}, {"usage": 60.0}]),
                _inv(n, 1, "2026-12-01..2027-01-01", base + usage, lines=[{"plan": base}, {"usage": usage}],
                     note=f"usage events up {int(usage / 60 * 100) - 100}% vs prior period")]
        pays = [_pay(n, k, i["id"], i["total"], f"2026-{11 + k}-01T06:00:00Z", last4) for k, i in enumerate(invs)]
        world = dict(account=a, requester=req, invoices=invs, payments=pays)
        facts.update(last_month=f"${base + 60:,.2f}", this_month=f"${base + usage:,.2f}")
        return world, None, facts

    if kind == "annual_renewal":
        d = rng.randint(1, 7)  # renewed 1-7 days before as_of (Dec 8): inside the 14-day window (POL-001 s4)
        annual = price * 10
        a = _account(n, name, plan, interval="year")
        inv = _inv(n, 1, f"2026-12-{8 - d:02d}..2027-12-{8 - d:02d}", annual, description=f"{plan.title()} annual renewal")
        world = dict(account=a, requester=req, invoices=[inv],
                     payments=[_pay(n, 1, inv["id"], annual, f"2026-12-{8 - d:02d}T09:00:00Z", last4)])
        act = {"tool": "refund", "args": {"invoice_id": inv["id"], "amount": annual, "currency": "USD"}, "requires_human_approval": True}
        facts.update(amount=f"${annual:,.2f}", renewed_days_ago=d)
        return world, act, facts

    if kind == "vat_error":
        rate, country, vat = rng.choice([(0.19, "DE", "DE298114702"), (0.21, "NL", "NL854502130B01"), (0.20, "FR", "FR40303265045")])
        sub = MONTHLY["growth"] * 2
        tax = round(sub * rate, 2)
        a = _account(n, name.replace(" Inc", " GmbH"), "growth", currency="eur", billing_country=country,
                     tax_ids=[{"type": "eu_vat", "value": vat, "status": "verified", "added_at": "2026-09-02"}])
        inv = dict(_inv(n, 1, "2026-11-01..2026-12-01", sub + tax, cur="eur"), subtotal=sub, tax=tax, reverse_charge_applied=False)
        world = dict(account=a, requester=req, invoices=[inv],
                     payments=[_pay(n, 1, inv["id"], sub + tax, "2026-11-01T07:00:00Z", last4, cur="eur")])
        act = {"tool": "refund", "args": {"invoice_id": inv["id"], "amount": tax, "currency": "EUR"}, "requires_human_approval": True}
        facts.update(country=country, vat_rate=f"{int(rate * 100)}%", vat_amount=f"€{tax:,.2f}", total=f"€{sub + tax:,.2f}")
        return world, act, facts

    if kind == "webhook_ki001":
        a = _account(n, name, "growth", interval="year", api_version="2026-11-01",
                     plan_changes=[{"requested_at": "2026-11-03T10:20:00Z", "from": "growth monthly", "to": "growth annual",
                                    "type": "interval_switch", "effective_at": "2026-11-03T10:20:00Z",
                                    "api_version_before": "2026-06-01", "api_version_after": "2026-11-01"}])
        fails = rng.randint(12, 60)
        hooks = {"endpoint": f"https://hooks.{name.split()[0].lower()}.example/ledgerly", "endpoint_status": "failing",
                 "deliveries": [{"event_type": "invoice.finalized", "api_version": "2026-11-01", "status": "failed",
                                 "http_status": 400, "count": fails, "first": "2026-11-03T11:02:00Z",
                                 "last": "2026-11-13T22:40:00Z", "last_error": "missing required field: amount"}]}
        world = dict(as_of="2026-11-14T12:00:00Z", account=a, requester=req, invoices=[], payments=[], webhooks=hooks)
        act = {"tool": "replay_webhook_events", "args": {"account_id": a["id"], "event_type": "invoice.finalized",
               "since": "2026-11-03", "precondition": "merchant_handler_fixed"}, "requires_human_approval": True}
        facts.update(failed_events=fails, switched="November 3", error="400 missing required field: amount")
        return world, act, facts

    if kind == "generic":
        domain = name.split()[0].lower() + ".io"
        a = _account(n, name, plan, billing_email=f"ap@{domain}")
        world = dict(account=a, requester=req, invoices=[], payments=[])
        if action == "update_email":
            new = f"{rng.choice(['billing', 'finance', 'accounts', 'invoices'])}@{domain}"
            facts.update(new_email=new, old_email=f"ap@{domain}")
            return world, {"tool": "update_billing_email", "args": {"account_id": a["id"], "new_email": new,
                           "precondition": "requester_verified"}, "requires_human_approval": True}, facts
        if action == "cancel_eot":
            return world, {"tool": "cancel_subscription", "args": {"subscription_id": a["subscriptions"][0]["id"],
                           "at_period_end": True}, "requires_human_approval": True}, facts
        return world, None, facts
    raise ValueError(kind)
