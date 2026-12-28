"""How work ends: exactly three labels, decided by plain code, never by a model.

  verified_complete  the goal is met and code checked it against the records
  blocked            waiting on ONE named record that is still pending; the agent looks again by itself
  escalated          a named person or team owns the next decision

Why three and not "done / not done": "90 closed" says little if 40 of them needed a person afterwards. And "I don't
know" hid two different things: "wait, the bank has not answered" and "a person must decide".

Two rules keep the labels honest:
  - escalated always has an owner. If nobody was named, code picks the team from the ticket's category.
  - blocked always has a record and a deadline. No record, or past the deadline, means escalated.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional

VERIFIED_COMPLETE, BLOCKED, ESCALATED = "verified_complete", "blocked", "escalated"
LABELS = (VERIFIED_COMPLETE, BLOCKED, ESCALATED)
LABEL_TEXT = {VERIFIED_COMPLETE: "Complete", BLOCKED: "Blocked", ESCALATED: "Escalated"}
OWNER_TEXT = {"engineering": "Engineering", "billing_team": "Billing", "support": "Support", "on_call": "On-call",
              "senior_support": "Senior support", "security": "Security", "sales": "Sales"}

# Record states that change by themselves. Anything else (failed, succeeded, open) will read the same tomorrow.
UNSETTLED = {"pending", "processing"}


@dataclass(frozen=True)
class EndLabel:
    label: str
    owner: Optional[str]          # who acts next; None only when nobody (complete) or the agent (blocked)
    next_step: str                # one plain sentence for Sam
    waiting_on: Optional[str] = None

    def as_dict(self) -> dict:
        return {"label": self.label, "owner": self.owner, "next_step": self.next_step, "waiting_on": self.waiting_on}


def pending_record(outputs: Iterable[Any], record_id: str) -> Optional[dict]:
    """The record with this id in the lookup results, if its status there is still pending. Else None."""
    def walk(o):
        if isinstance(o, dict):
            if o.get("id") == record_id:
                yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    rows = [r for out in outputs for r in walk(out)] if record_id else []
    # The newest view wins: a record looked up twice may have settled in between.
    return rows[-1] if rows and rows[-1].get("status") in UNSETTLED else None


def record_kind(row: dict) -> str:
    return "webhook_event" if "event_type" in row else "payment"


def investigation_owner(category: str, named: Optional[str]) -> str:
    if named in ("engineering", "billing_team"):
        return named
    if named == "merchant":
        return "support"          # the merchant is not our queue: Sam owns telling them
    return "billing_team" if category == "billing_dispute" else "engineering"


def investigation_label(status: str, category: str, *, next_step_owner: Optional[str] = None,
                        waiting_on: Optional[str] = None) -> EndLabel:
    """The investigation agent's own job: find where it broke and who must fix it."""
    if status == "found":
        return EndLabel(VERIFIED_COMPLETE, None, "The cause is found and checked against the records.")
    if status == "blocked" and waiting_on:
        return EndLabel(BLOCKED, None, f"Waiting for {waiting_on} to settle, then the agent looks again.", waiting_on)
    owner = investigation_owner(category, next_step_owner)
    return EndLabel(ESCALATED, owner, f"{OWNER_TEXT[owner]} takes it from the lookups so far.")


# Route -> (owner, what they do). The route is already code (orchestrator/routes.py); this only names the desk.
ROUTE_OWNER = {
    "auto_draft": ("support", "Check the drafted reply and send it."),
    "human_approval": ("support", "Check the facts, then decide."),
    "engineering_handoff": ("engineering", "Fix the API problem."),
    "page_oncall": ("on_call", "Handle the outage."),
    "escalate_human": ("senior_support", "Answer the customer."),
    "human_review": ("support", "Review the ticket and answer the customer."),
    "security_review": ("security", "Verify who sent this before anything changes."),
    "clarify": ("support", "Send the customer the one open question."),
    "sales_handoff": ("sales", "Confirm the terms with the customer."),
}


def ticket_label(*, ticket_status: str, route: Optional[str], flagged: bool = False,
                 action_status: Optional[str] = None, action_type: Optional[str] = None,
                 execution_status: Optional[str] = None, held_by_switch: bool = False, executable: bool = False,
                 investigation: Optional[dict] = None, bug: Optional[dict] = None,
                 now: Optional[datetime] = None) -> Optional[EndLabel]:
    """Where the whole TICKET stands, worked out from the database each time it is read, so it cannot go stale.

    A found cause does not complete a ticket (engineering still has to fix it) and neither does a drafted reply (Sam
    still has to send it). Only money that the ledger confirms, or a ticket a person resolved, is complete.
    None = the AI has not processed this ticket yet."""
    if ticket_status == "resolved":
        return EndLabel(VERIFIED_COMPLETE, None, "Resolved.")
    if route is None and not flagged:
        return None
    if flagged:
        return EndLabel(ESCALATED, "support", "Verify who really sent this. The AI will not act on it.")
    what = (action_type or "action").replace("_", " ")
    if action_status == "pending":
        return EndLabel(ESCALATED, "support", f"Approve or decline the {what}.")
    if action_status == "rejected":
        return EndLabel(ESCALATED, "support", f"The {what} was declined: tell the customer.")
    if action_status == "failed" or execution_status == "failed":
        return EndLabel(ESCALATED, "support", f"The {what} could not be carried out: check it by hand.")
    if action_status in ("approved", "executed"):
        if execution_status == "succeeded":
            return EndLabel(VERIFIED_COMPLETE, None, f"The {what} was carried out and is in the payment records.")
        if held_by_switch:
            return EndLabel(ESCALATED, "support", f"A kill switch is holding the {what}: a person must release it.")
        if executable and action_status == "approved":
            return EndLabel(BLOCKED, None, f"Approved. Waiting for the executor to carry out the {what}.", "the executor")
        return EndLabel(ESCALATED, "support", f"Approved. Carry out the {what} by hand.")
    inv = investigation or {}
    if inv.get("status") == "blocked" and inv.get("waiting_on"):
        gave_up = inv.get("gave_up") or (now is not None and inv.get("deadline") is not None and now > inv["deadline"])
        if gave_up:
            return EndLabel(ESCALATED, "billing_team" if inv.get("kind") == "payment" else "engineering",
                            f"{inv['waiting_on']} never settled in time: a person checks it.")
        return EndLabel(BLOCKED, None, f"Waiting for {inv['waiting_on']} to settle, then the AI looks again.",
                        inv["waiting_on"])
    if bug:      # orchestrator/bug_handoff.py: a bug report waits for Sam, sits with engineering, or is not ours
        if bug["status"] == "pending":
            return EndLabel(ESCALATED, "support", "Approve the drafted bug report." if bug["match"] == "new"
                            else "Decide if this is the same bug as one already logged.")
        if bug["status"] == "not_a_bug":
            return EndLabel(ESCALATED, "support", "Not a Ledgerly bug: tell the customer what to change on their side.")
        if bug["bug_status"] == "fixed":
            return EndLabel(ESCALATED, "support", f"{bug['bug_id']} is fixed: send the closing reply.")
        return EndLabel(ESCALATED, "engineering", f"Fix {bug['bug_id']}. Support sends the reply.")
    owner, todo = ROUTE_OWNER.get(route, ("support", "Review the ticket."))
    return EndLabel(ESCALATED, owner, todo)


def deadline(kind: Optional[str], since: datetime, cfg: dict) -> datetime:
    hours = cfg["give_up_after_hours"]
    return since + timedelta(hours=hours.get(kind, min(hours.values())))
