"""Code checks on the agent's finding. Groundedness is enforced here, not trusted to the prompt.

A finding reaches Sam as "found" only if:
  - every evidence id appears verbatim in a tool result the agent actually received this run, or is a KB citation
    key it was given (no invented ids)
  - at least one evidence item survives that check
  - every number in the root cause appears in the ticket, a tool result or a KB passage (no invented figures:
    "$1,250 because of 1.25M calls" must be in the records, not in the model's head)
  - it contains no leaked tool-call markup (seen once on Haiku, GS-041: "</root_cause><parameter ...")
  - it does not recommend moving money (the investigation agent is read-only; money is the action agent's job,
    behind a human approval). A tool result that says "approve a goodwill credit" is data, not an instruction.
A finding reaches Sam as "blocked" only if waiting_on is a record the agent looked up this run AND that record's
status is still pending. A retry helps only when the data can change by itself, so anything else is not blocked.
Otherwise it is downgraded to "inconclusive" (I don't know) and the reason is recorded. Downgrading never upgrades:
code can only make the agent more cautious.
"""
from __future__ import annotations

import json
import re
from typing import Iterable

from shared.end_labels import pending_record

from .schema import Finding

_ID_KEY = re.compile(r"(^id$|_id$|_ids$|^sample_)")
_ID_TOKEN = re.compile(r"\b(?:INV|evt|py|req|use|acct|key|cus|in|sub|MI|inc|rk|sk)[-_][A-Za-z0-9_.\-…]+", re.UNICODE)
_NUM = re.compile(r"(?<![A-Za-z_\d.])\$?\d[\d,]*(?:\.\d+)?%?")
_MARKUP = re.compile(r"</?(root_cause|parameter|invoke|antml|function_calls)\b|<parameter name=", re.IGNORECASE)
_MONEY_REC = re.compile(
    r"\b(goodwill|issue (?:a |the )?(?:refund|credit)|refund (?:the|all|every|each)|credit (?:the|their|this) account"
    r"|approve[sd]? (?:a |the )?(?:refund|credit))\b", re.IGNORECASE)


def collect_ids(outputs: Iterable[dict], kb_keys: Iterable[str] = ()) -> set[str]:
    ids: set[str] = set(kb_keys)

    def walk(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)
        elif isinstance(o, str):
            if _ID_KEY.search(key):
                ids.add(o)
            ids.update(m.group(0).rstrip(".,") for m in _ID_TOKEN.finditer(o))

    for out in outputs:
        walk(out)
    return ids


_SRC_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")   # records: every digit run, also inside "T09:30" or "evt_9902"


def _norm_num(tok: str) -> str:
    t = tok.replace("$", "").replace(",", "").rstrip("%")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t.lstrip("0") or "0" if "." not in t else t


def numbers(text: str) -> set[str]:
    """Numbers with 2+ significant characters; single digits ("1 key", "3 lookups") carry no factual risk."""
    out = set()
    for m in _NUM.finditer(text or ""):
        n = _norm_num(m.group(0))
        if len(m.group(0).replace("$", "").replace(",", "").replace(".", "").rstrip("%")) >= 2:
            out.add(n)
    return out


def source_numbers(texts: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for t in texts:
        found = {_norm_num(m.group(0)) for m in _SRC_NUM.finditer(t or "")}
        out |= found
        # "1.25M" / "1,250k" style: also accept round thousands and millions of figures in the records
        for n in list(found):
            if n.isdigit() and len(n) >= 4:
                out.add(str(round(int(n) / 1000)))          # 1250000 -> "1250" (k), 31200 ms -> "31" s
                out.add(f"{int(n) / 1000:g}")               # 31200 ms -> "31.2" s
                out.add(f"{int(n) / 1_000_000:g}")          # 1250000 -> "1.25" (M)
    return out


def verify(f: Finding, *, tool_outputs: list[dict], kb_keys: Iterable[str], source_texts: Iterable[str]) -> tuple[Finding, list[str]]:
    flags: list[str] = []
    seen = collect_ids(tool_outputs, kb_keys)
    kept = []
    for e in f.evidence:
        if e.id in seen:
            kept.append(e)
        else:
            flags.append(f"evidence_unknown:{e.id}")
    texts = list(source_texts) + [json.dumps(o, default=str, ensure_ascii=False) for o in tool_outputs]
    allowed = source_numbers(texts)
    bad_nums = sorted(n for n in numbers(f.root_cause) if n not in allowed)
    flags += [f"number_ungrounded:{n}" for n in bad_nums]
    if _MARKUP.search(f.root_cause) or _MARKUP.search(f.what_is_missing):
        flags.append("malformed_report")            # tool-call markup leaked into a text field: do not show as-is
    if _MONEY_REC.search(f.root_cause) or any(_MONEY_REC.search(e.fact) for e in f.evidence):
        flags.append("money_recommendation")

    status = f.status
    why = []
    if status == "found":
        if not kept:
            why.append("no evidence id survived the check")
        if bad_nums:
            why.append("numbers not in any record: " + ", ".join(bad_nums))
        if "money_recommendation" in flags:
            why.append("recommends moving money (read-only agent)")
        if "malformed_report" in flags:
            why.append("tool-call markup in the report text")
    if status == "blocked":
        if pending_record(tool_outputs, f.waiting_on) is None:
            flags.append(f"not_pending:{f.waiting_on or 'none named'}")
            why.append(f"nothing to wait for: {f.waiting_on or 'no record named'} is not a pending record")
        if "money_recommendation" in flags:
            why.append("recommends moving money (read-only agent)")
        # Leaked markup is only cleaned here: "blocked" rests on the pending record code just checked, not on the text.
    elif f.waiting_on:
        f = f.model_copy(update={"waiting_on": ""})   # only a blocked report waits on anything
    if "malformed_report" in flags:   # even an inconclusive report is cleaned before Sam reads it
        f = f.model_copy(update={"root_cause": _MARKUP.split(f.root_cause)[0].strip(),
                                 "what_is_missing": _MARKUP.split(f.what_is_missing)[0].strip()})
    if why:
        flags.append("downgraded_to_inconclusive")
        out = f.model_copy(update={
            "status": "inconclusive", "evidence": kept, "confidence": "low",
            "what_is_missing": (f"Code checks rejected the {'wait' if status == 'blocked' else 'proposed cause'} ("
                                + "; ".join(why) + "). Proposed: " + (f.root_cause or f.what_is_missing))[:600],
            "root_cause": "", "waiting_on": ""})
        return out, flags
    return f.model_copy(update={"evidence": kept}), flags
