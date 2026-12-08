"""PII redaction before text reaches a MODEL (data minimization). shared/redact.py covers traces.

Same patterns as shared/redact.py (cards Luhn-checked, so invoice numbers survive; expiry; SSNs; phones), with
two differences for model input: emails are kept, because a billing-email change needs the new address, and
the kinds found are returned for the audit log. Intended for the ingest guard; the action agent applies it today.
"""
from __future__ import annotations

import re

from .redact import _CARD as _PAN, _EXP, _PHONE, _SSN, _luhn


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
