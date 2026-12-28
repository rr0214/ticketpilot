"""Is it our bug, and is it already logged? Plain code over what the agents already found. No model call, $0.

Two wrong answers, and they do not cost the same:
  - a duplicate report annoys an engineer for a minute
  - a WRONG MATCH hides a new bug under an old one, and nobody ever fixes it
So code links a ticket by itself only on hard evidence: same product area AND the same specific error code
(tax_location_invalid), with exactly one such open bug. A bare "500" or "TypeError" is never enough, because
different bugs share it. Anything softer only ranks the closest bugs for Sam to pick from.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Optional

# First hit wins, so the more specific areas come first ("invoice.paid webhook" is a webhooks problem).
AREAS: list[tuple[str, str]] = [
    ("webhooks", r"webhook"),
    ("sdk", r"\bsdk\b|ledgerly-(?:node|python|ruby|php|go|java)"),
    ("credit_notes", r"credit[ _-]?notes?\b|/v1/credit_notes"),
    ("export", r"\bcsv\b|\bexport"),
    ("pdf", r"\bpdfs?\b"),
    ("api_keys", r"\bapi[ -]?keys?\b|\b401\b|key rotation"),
    ("tax", r"\btax(?:es)?\b|\bvat\b|tax_"),
    ("subscriptions", r"/subscriptions\b|\bsubscriptions?\b|suscripci"),
    ("coupons", r"\bcoupons?\b"),
    ("payments", r"/payments\b|\bpayments?\b|\bcharges?\b"),
    ("invoices", r"\binvoices?\b|\bfacturas?\b"),
    ("reports", r"\breports?\b|\bdashboard\b"),
]
OUR_SDK = re.compile(r"ledgerly-(?:node|python|ruby|php|go|java)|\bledgerly\s+(?:\w+\s+)?sdk\b|\byour\s+(?:\w+\s+)?sdk\b", re.I)
# Error codes that many different problems share. They describe the symptom, not the bug.
GENERIC_CODES = {"internal_error", "internal_server_error", "server_error", "api_error", "bad_request", "invalid_request",
                 "invalid_request_error", "not_found", "resource_missing", "unauthorized", "invalid_api_key",
                 "authentication_error", "insufficient_scope", "forbidden", "rate_limited", "rate_limit_exceeded",
                 "too_many_requests", "account_suspended", "processor_unavailable", "service_unavailable",
                 "bad_gateway", "gateway_timeout", "timeout", "validation_error", "parameter_missing", "parameter_invalid"}
_CODE = re.compile(r"[a-z]+(?:_[a-z]+)+")
_STATUS = re.compile(r"\b([45]\d\d)(?=s\b|\b)")
_STOP = set("""the and for that this with when from have has had was were are not but our your you all any can cannot
get gets getting got after before since then than they them there their its it's into out over just been being will would
could should does did done what why how who which while every each some more most only also same still now today yesterday
morning week month please thanks thank hello team hey ledgerly ticket help issue problem error errors failing fails failed
fail broken bug api call calls request requests returns returned return response using use used works worked working fine
nothing changed change side something look need way anyone know sure seems like back both one two about where well""".split())


@dataclass
class Signature:
    """What identifies a bug, taken from the ticket and the agents' output."""
    area: str = "other"
    error_code: Optional[str] = None      # specific codes only; a generic one is dropped
    http_status: Optional[str] = None
    kb_refs: list[str] = field(default_factory=list)     # KB documents the investigation cited as evidence
    words: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _words(text: str) -> list[str]:
    toks = re.findall(r"[a-záéíóúñ]{4,}", text.lower())
    return sorted({t.rstrip("s") for t in toks if t not in _STOP})


def signature(subject: str, body: str, error_code: Optional[str] = None, evidence_ids: Iterable[str] = ()) -> Signature:
    """error_code is what triage copied from the ticket. It counts only if it really is in the ticket's text."""
    text = f"{subject}\n{body}"
    code = (error_code or "").strip().lower()
    if not (_CODE.fullmatch(code) and code in text.lower() and code not in GENERIC_CODES):
        code = ""
    st = _STATUS.search(text)
    # The subject says what the ticket is about; the body often mentions other things in passing.
    area = next((a for t in (subject, body) for a, rx in AREAS if re.search(rx, t, re.I)), "other")
    kb = sorted({e.split("§")[0] for e in evidence_ids if re.match(r"(KI|TS)-\d+", e)})
    return Signature(area, code or None, st.group(1) if st else None, kb, _words(text))


@dataclass
class Match:
    kind: str                       # clear | unsure | new
    candidates: list[str]           # bug ids, best first (max 3)
    strong: bool = False            # same specific error code, or the records cite that bug's own KB page


def match(sig: Signature, open_bugs: list[dict[str, Any]], not_bugs: Iterable[str] = ()) -> Match:
    """open_bugs: dicts with id, area, error_code, http_status, kb_refs, title, summary."""
    skip = set(not_bugs)
    bugs = [b for b in open_bugs if b["id"] not in skip]
    exact = [b["id"] for b in bugs if sig.error_code and b["error_code"] == sig.error_code and b["area"] == sig.area]
    if len(exact) == 1:
        return Match("clear", exact, True)
    scored, strong = [], False
    for b in bugs:
        shared = len(set(sig.words) & set(_words(f"{b['title']} {b['summary']}")))
        same_area = b["area"] == sig.area
        code, kb = bool(sig.error_code) and b["error_code"] == sig.error_code, bool(set(sig.kb_refs) & set(b["kb_refs"] or []))
        strong |= code or kb
        score = 8 * code + 6 * kb \
            + (3 if same_area and sig.http_status and b["http_status"] == sig.http_status else 0) \
            + (shared if same_area and shared >= 2 else 0)
        if score:
            scored.append((-score, b["id"]))
    top = [i for _, i in sorted(scored)[:3]]
    return Match("unsure" if top else "new", top, strong)


# ---------------------------------------------------------------------------------------- is it our bug at all?
@dataclass
class Gate:
    verdict: str                    # maybe (a person decides) | not_a_bug | skip (no handoff row at all)
    reason: str


def gate(*, category: str, priority: str, flagged: bool, failed: bool, proposals: int, status: Optional[str],
         owner: Optional[str], text: str) -> Gate:
    """status and owner come from the investigation agent. Its "found" can be wrong (its eval gate is not met), so
    it can only suggest. "Not our bug" needs the strongest answer it can give, and Sam can overrule even that."""
    if flagged:
        return Gate("skip", "flagged ticket: a person verifies the sender first")
    if failed:
        return Gate("skip", "a step failed: a person takes the ticket")
    if priority == "P1" or category == "outage":
        return Gate("skip", "outage: on-call is already paged, and the incident owns it")
    # A webhook replay may be waiting for approval on an api_bug ticket; the defect behind it still gets checked.
    if status == "blocked" or (proposals and category != "api_bug"):
        return Gate("skip", "another step owns this ticket for now")
    if category != "api_bug" and owner != "engineering":
        return Gate("skip", "not a product problem")
    if status == "found" and owner == "engineering":
        return Gate("maybe", "The records point to a problem on Ledgerly's side.")
    if status == "found" and owner == "merchant":
        if OUR_SDK.search(text):
            return Gate("maybe", "The AI blames the customer's code, but the ticket names a Ledgerly SDK, and that code is ours.")
        return Gate("not_a_bug", "The records show the fix is in the customer's own system.")
    return Gate("maybe", "The AI could not confirm the cause, so check this before engineering spends time on it.")
