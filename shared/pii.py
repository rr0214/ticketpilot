"""PII redaction before text reaches a model or a trace (data minimization).

Narrow, high-precision patterns for the identifiers a billing ticket should never carry: card numbers (Luhn
checked, so invoice numbers survive), US SSNs and phone numbers. Emails are NOT redacted: a billing email
change needs the new address. Intended for the ingest guard; the action agent applies it today.
"""
from __future__ import annotations

import re

_PAN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
_EXP = re.compile(r"\bexp(?:iry|\.)?\s*\d{2}/\d{2,4}\b", re.I)


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total, alt = total + d, not alt
    return total % 10 == 0


def redact(text: str) -> tuple[str, list[str]]:
    """Returns (redacted text, kinds found). Kinds go to the audit log; the values never do."""
    found: list[str] = []

    def pan(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and _luhn(digits):
            found.append("card_number")
            return "[CARD REDACTED]"
        return m.group(0)

    text = _PAN.sub(pan, text)
    text, n = _SSN.subn("[SSN REDACTED]", text)
    found += ["ssn"] * bool(n)
    text, n = _EXP.subn("[EXPIRY REDACTED]", text)
    found += ["card_expiry"] * bool(n)
    text, n = _PHONE.subn("[PHONE REDACTED]", text)
    found += ["phone"] * bool(n)
    return text, sorted(set(found))
