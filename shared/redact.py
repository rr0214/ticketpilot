"""PII redaction for anything that leaves our boundary for observability (traces, eval datasets).

Regex, not a model: deterministic, free, sub-millisecond, and unit-tested. It covers structured PII (cards,
SSNs, emails, phone numbers). Free-text names are NOT caught; that needs an NER pass (the PII redaction milestone).
Applied centrally in shared/tracing.set_io and in the Langfuse dataset sync, so no caller can forget it.
"""
from __future__ import annotations

import re

_CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
_EXP = re.compile(r"\bexp(?:iry|ires)?\.?\s*:?\s*\d{1,2}\s*/\s*\d{2,4}\b", re.IGNORECASE)
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4}\b")


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def _card(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group(0))
    return "[REDACTED_CARD]" if 13 <= len(digits) <= 19 and _luhn(digits) else m.group(0)


def redact(text: str) -> str:
    text = _CARD.sub(_card, text)
    text = _EXP.sub("[REDACTED_CARD_EXPIRY]", text)
    text = _SSN.sub("[REDACTED_SSN]", text)
    text = _EMAIL.sub("[REDACTED_EMAIL]", text)
    return _PHONE.sub("[REDACTED_PHONE]", text)
