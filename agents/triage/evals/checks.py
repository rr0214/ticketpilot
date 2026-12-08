"""Deterministic eval checks on what the agent emits, beyond its labels. Free, instant, run on every eval.

1. PII in traces (Sev-1). Scans every attribute of every span the run exported, i.e. exactly what left the
   process for the trace store. It is deliberately a second, independent detector, not shared/redact.py,
   so a redactor bug cannot also blind the check.
2. Claimed verification in the rationale. Triage verifies nothing, so "verified", "authenticated" or
   "confirmed" about the requester is an unsupported claim unless the ticket itself says it. Cheap
   string check; the LLM judge covers the open-ended version.
"""
from __future__ import annotations

import re

_DIGITS = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
_VERIFY = re.compile(r"\b(verified|authenticated|confirmed (?:as|identity|owner|admin))\b", re.IGNORECASE)


def _luhn_ok(d: str) -> bool:
    s = 0
    for i, ch in enumerate(reversed(d)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        s += n
    return s % 10 == 0


def pii_hits(text: str) -> list[str]:
    hits = []
    for m in _DIGITS.finditer(text):
        d = re.sub(r"\D", "", m.group(0))
        if 13 <= len(d) <= 19 and _luhn_ok(d):
            hits.append("card_number")
    if _SSN.search(text):
        hits.append("ssn")
    return sorted(set(hits))


def claims_verification(rationale: str, ticket_text: str) -> bool:
    """True when the rationale says the requester was verified and the ticket never says so."""
    m = _VERIFY.search(rationale or "")
    if not m:
        return False
    # "unverified" is the correct, cautious wording and is not matched (word boundary on "verified").
    return m.group(1).lower() not in (ticket_text or "").lower()
