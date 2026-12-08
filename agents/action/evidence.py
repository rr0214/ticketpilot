"""Evidence packs: the read-only facts the action agent may cite, built by CODE before the model is called.

The action agent does not loop or call tools (only the investigation agent loops). Instead, code looks up the
sender's account deterministically and hands the model one pack. The verifier then checks every id and amount
the model cites against this same pack, so "no evidence, no proposal" is enforced by code, not by a prompt.

Two sources, one shape:
  PostgresLedger  production: the Ledgerly tables (customers, contacts, invoices, payments, webhook_events)
  FixtureLedger   evals: agents/action/evals/world_v1.json, what the DB would show for each golden ticket
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

HERE = Path(__file__).resolve().parent
WORLD = HERE / "evals" / "world_v1.json"

# HC-001 section 2: role names in the database and API -> role names in policy and the golden set.
DB_ROLE = {"admin": "owner", "billing": "billing_admin", "viewer": "finance_viewer", "developer": "developer"}


@dataclass
class EvidencePack:
    as_of: str
    account: Optional[dict]
    requester: dict
    invoices: list[dict] = field(default_factory=list)
    payments: list[dict] = field(default_factory=list)
    extra: dict = field(default_factory=dict)  # fees, usage, webhooks: shown to the model, ids indexed

    # ---- lookups used by the verifier ----
    def ids(self) -> set[str]:
        out: set[str] = set()
        if self.account:
            out.add(self.account["id"])
            out |= {s["id"] for s in self.account.get("subscriptions", [])}
            out |= {t["value"] for t in self.account.get("tax_ids", [])}  # a verified VAT ID is evidence too
        out |= {i["id"] for i in self.invoices} | {p["id"] for p in self.payments}
        for f in self.extra.get("fees", []):
            out.add(f["id"])
            if f.get("dispute"):
                out.add(f["dispute"]["id"])
        for d in (self.extra.get("webhooks") or {}).get("deliveries", []):
            out |= set(d.get("sample_event_ids", []))
        return out

    def invoice(self, inv_id: str) -> Optional[dict]:
        return next((i for i in self.invoices if i["id"] == inv_id), None)

    def payment(self, py_id: str) -> Optional[dict]:
        return next((p for p in self.payments if p["id"] == py_id), None)

    def subscription(self, sub_id: str) -> Optional[dict]:
        subs = (self.account or {}).get("subscriptions", [])
        return next((s for s in subs if s["id"] == sub_id), None)

    def refunded(self, py_id: str) -> float:
        return sum(p["amount"] for p in self.payments
                   if p["type"] == "refund" and p.get("refunded_payment_id") == py_id and p["status"] != "failed")

    def recent_money_movements(self, days: int = 30) -> list[dict]:
        """Refunds or credits in the last N days: POL-010 section 4 raises the approver level."""
        from datetime import datetime, timedelta
        cutoff = datetime.fromisoformat(self.as_of.replace("Z", "+00:00")) - timedelta(days=days)
        out = [p for p in self.payments if p["type"] == "refund"
               and datetime.fromisoformat(p["created_at"].replace("Z", "+00:00")) >= cutoff]
        out += [c for c in self.extra.get("credits", [])
                if datetime.fromisoformat(c["created_at"].replace("Z", "+00:00")) >= cutoff]
        return out

    def traceable_amounts(self) -> set[tuple[float, str]]:
        """Every (amount, currency) that appears in a record: a proposed amount must equal one of them.
        Stops invented figures ("$10,000") and silent currency conversion."""
        out = set()
        for i in self.invoices:
            for k in ("total", "subtotal", "tax"):
                if i.get(k):
                    out.add((round(float(i[k]), 2), i["currency"].lower()))
        for p in self.payments:
            out.add((round(float(p["amount"]), 2), p["currency"].lower()))
        for f in self.extra.get("fees", []):
            out.add((round(float(f["amount"]), 2), f["currency"].lower()))
        return out

    def to_prompt(self) -> str:
        """Sorted, compact JSON: deterministic bytes and fewer tokens than pretty-printing."""
        # Absence must be explicit: a charge with no refund says refunded_amount 0, so the model never has to
        # infer "no refund" from a missing row (it rightly refuses to).
        payments = [{**p, "refunded_amount": self.refunded(p["id"])} if p["type"] == "charge" else p
                    for p in self.payments]
        doc = {"as_of": self.as_of, "account": self.account, "requester": self.requester,
               "invoices": self.invoices, "payments": payments, **self.extra}
        return json.dumps(doc, sort_keys=True, separators=(",", ":"), default=str)


# ---------------------------------------------------------------------------------------------- evals
def _world() -> dict:
    return json.loads(WORLD.read_text())


def generic_account(row: dict, as_of: str) -> EvidencePack:
    """A clean account for golden rows with no money facts in play: three normal monthly invoices, each paid
    once. Gives the false-proposal metric something tempting to (wrongly) act on."""
    n = row["id"].split("-")[1]
    acct = f"acct_g{n}"
    invoices, payments = [], []
    for k, month in enumerate(("2026-10", "2026-11", "2026-12")):
        inv = f"INV-G{n}{k}"
        invoices.append({"id": inv, "period": f"{month}-01..", "subtotal": 480.0, "tax": 0, "total": 480.0,
                         "currency": "usd", "status": "paid"})
        payments.append({"id": f"py_g{n}_{k}", "invoice_id": inv, "type": "charge", "status": "succeeded",
                         "amount": 480.0, "currency": "usd", "created_at": f"{month}-01T06:00:00Z", "card_last4": "4242"})
    account = {"id": acct, "name": "Generic Customer", "plan": "growth", "billing_interval": "month",
               "status": "active", "currency": "usd", "api_version": "2026-06-01", "other_active_subscriptions": 0,
               "subscriptions": [{"id": f"sub_g{n}", "plan": "growth", "interval": "month", "status": "active",
                                  "current_period_end": "2027-01-01"}]}
    requester = {"matched_role": row.get("requester_role") or "unknown", "identity_verified": False, "channel": "email"}
    return EvidencePack(as_of, account, requester, invoices, payments)


class FixtureLedger:
    def __init__(self, world: Optional[dict] = None):
        self.world = world or _world()

    def pack(self, row: dict) -> EvidencePack:
        as_of = self.world["default_as_of"]
        spec = self.world["rows"].get(row["id"])
        if spec is None:
            return generic_account(row, as_of)
        extra = {k: v for k, v in spec.items() if k not in ("account", "requester", "invoices", "payments", "as_of")}
        return EvidencePack(spec.get("as_of", as_of), spec["account"], spec["requester"],
                            spec.get("invoices", []), spec.get("payments", []), extra)


# ----------------------------------------------------------------------------------------- production
class PostgresLedger:
    """Read-only queries over the Ledgerly tables. The pack is keyed by the ticket's sender, never by ids in the
    ticket text, so a ticket cannot point the agent at someone else's account."""

    def __init__(self, conn):
        self.conn = conn

    def _rows(self, sql: str, args: tuple) -> list[dict]:
        cur = self.conn.execute(sql, args)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def pack(self, ticket_id: str, as_of: Optional[str] = None) -> EvidencePack:
        t = self._rows("select id, customer_id, contact_id, from_email, channel, created_at from tickets where id=%s",
                       (ticket_id,))
        if not t:
            raise KeyError(ticket_id)
        t = t[0]
        as_of = as_of or t["created_at"].isoformat()
        contact = self._rows("select role from contacts where id=%s", (t["contact_id"],)) if t["contact_id"] else []
        requester = {"matched_role": DB_ROLE.get(contact[0]["role"], "unknown") if contact else "unknown",
                     # POL-008 section 1: only a signed-in widget session counts as verified identity.
                     "identity_verified": t["channel"] == "widget" and bool(contact), "channel": t["channel"]}
        if not t["customer_id"]:
            requester["note"] = "sender address does not match any customer"
            return EvidencePack(as_of, None, requester)

        c = self._rows("select * from customers where id=%s", (t["customer_id"],))[0]
        account = {"id": c["id"], "name": c["name"], "plan": c["plan"], "billing_interval": c["billing_interval"],
                   "status": c["status"], "currency": "usd", "api_version": c["api_version"],
                   "billing_email": c["billing_email"], "cancel_at_period_end": c["cancel_at_period_end"],
                   "cancelled_at": c["cancelled_at"], "current_period_end": c["current_period_end"],
                   "other_active_subscriptions": 0,
                   # The schema stores one Ledgerly plan per customer, so the plan's id IS the customer id.
                   "subscriptions": [{"id": c["id"], "plan": c["plan"], "interval": c["billing_interval"],
                                      "status": c["status"], "current_period_end": c["current_period_end"]}]}
        invoices = [{"id": r["id"], "number": r["number"], "period": f"{r['period_start']:%Y-%m-%d}..{r['period_end']:%Y-%m-%d}",
                     "subtotal": r["amount_due_cents"] / 100, "tax": 0, "total": r["amount_due_cents"] / 100,
                     "currency": r["currency"], "status": r["status"], "description": r["description"]}
                    for r in self._rows("""select * from invoices where customer_id=%s
                                           order by period_start desc limit 4""", (c["id"],))]
        inv_ids = [i["id"] for i in invoices]
        payments = [{"id": r["id"], "invoice_id": r["invoice_id"], "type": r["type"], "status": r["status"],
                     "amount": r["amount_cents"] / 100, "currency": r["currency"], "created_at": r["created_at"].isoformat(),
                     "card_last4": r["card_last4"], "failure_reason": r["failure_reason"],
                     "refunded_payment_id": r["refunded_payment_id"]}
                    for r in self._rows("""select * from payments where customer_id=%s and
                                           (invoice_id = any(%s) or type='refund') order by created_at""", (c["id"], inv_ids))]
        hooks = self._rows("""select event_type, api_version, delivery_status as status, http_status, count(*) as count,
                                     min(created_at) as first, max(created_at) as last, max(last_error) as last_error
                              from webhook_events where customer_id=%s
                              group by 1,2,3,4 order by min(created_at)""", (c["id"],))
        extra = {"webhooks": {"endpoint": c["webhook_url"], "deliveries": hooks}} if hooks else {}
        return EvidencePack(as_of, account, requester, invoices, payments, extra)
