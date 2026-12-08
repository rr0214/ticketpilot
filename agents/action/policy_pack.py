"""The fixed policy pack the action agent reasons over, and the citation resolver the verifier uses.

Why a fixed pack instead of retrieval: money decisions hinge on a closed set of ~16 current policies (~10K tokens).
Sending all of them, prompt-cached, means a retrieval miss can never cause a wrong refund, every call sees the
same text (cache hit ~100% after the first call), and an auditor can name exactly what the agent read.
Superseded documents (POL-002) are excluded on purpose: the agent cannot cite what it never sees.
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path

from shared.llm import ROOT

KB = ROOT / "kb"
PACK_IDS = (
    "POL-001", "POL-003", "POL-004", "POL-005", "POL-006", "POL-007", "POL-008", "POL-009", "POL-010", "POL-011",
    "HC-001", "HC-006", "HC-014", "HC-008", "HC-009", "KI-001", "TS-002", "RB-003",
)
CITE_RE = re.compile(r"^((?:HC|POL|API|TS|RB|KI|REF)-\d{3})§(\d+)$")
_SECTION_RE = re.compile(r"^## (\d+)\.", re.M)


def _path(doc_id: str) -> Path:
    hits = list(KB.glob(f"*/{doc_id}-*.md"))
    if len(hits) != 1:
        raise FileNotFoundError(f"{doc_id}: expected one KB file, found {len(hits)}")
    return hits[0]


def _body(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
        text = m.group(2)
    return meta, text


@lru_cache(maxsize=1)
def sections() -> dict[str, set[int]]:
    """doc id -> section numbers, for every current doc in the KB (not only the pack)."""
    out: dict[str, set[int]] = {}
    for p in KB.glob("*/*.md"):
        m = re.match(r"^((?:HC|POL|API|TS|RB|KI|REF)-\d{3})-", p.name)
        if not m:
            continue
        meta, body = _body(p.read_text())
        if meta.get("status", "current") != "current":
            continue  # superseded docs never resolve
        out[m.group(1)] = {int(n) for n in _SECTION_RE.findall(body)}
    return out


def resolves(citation: str) -> bool:
    m = CITE_RE.match(citation.strip())
    return bool(m) and int(m.group(2)) in sections().get(m.group(1), set())


@lru_cache(maxsize=1)
def render() -> tuple[str, str]:
    """(pack text, short hash). Deterministic order and bytes, so the prompt cache prefix never changes."""
    parts = []
    for doc_id in PACK_IDS:
        meta, body = _body(_path(doc_id).read_text())
        parts.append(f'<doc id="{doc_id}" title="{meta.get("title", "")}" status="{meta.get("status", "")}">\n'
                     f"{body.strip()}\n</doc>")
    text = "<policy_pack>\n" + "\n\n".join(parts) + "\n</policy_pack>"
    return text, hashlib.sha256(text.encode()).hexdigest()[:12]
