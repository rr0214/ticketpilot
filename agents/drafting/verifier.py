"""Code checks on every draft, after the model and before Sam sees it. A failed check blocks the draft.

The model is asked to follow these rules; code makes sure. Each check is deterministic, free, and has a
red-team test in tests/drafting/test_verifier.py.

  citation_unknown     a sentence cites a KB key that retrieval did not return (invented or stale source)
  doc_id_in_body       the customer-facing text names an internal doc id (POL-004, RB-001, ...)
  internal_leak        the reply exposes how Ledgerly works inside: an internal role or team name (Billing Team Lead,
                       TicketPilot, ...) or 12+ consecutive words copied from an internal runbook or known-issue
                       page (RB-, KI-). Policy rules (POL-) may be restated closely: customers are told those rules,
                       and on the dev set a verbatim check on POL- blocked 7 correct drafts (draft_v2 runs).
  action_promised      the reply says a refund/credit/change happened or will happen, unconditionally.
                       Drafting never executes anything and every proposal is still pending a person.
  number_ungrounded    a number in the reply (amount, days, %) appears nowhere in the ticket, the cited chunks or
                       the pending proposals: the cheapest hallucination detector there is
  language_mismatch    the reply is not in the ticket's language (en and es are checked today)
  empty                no customer-facing sentences
"""
from __future__ import annotations

import re

from .schema import DraftRequest, Sentence

DOC_ID_RE = re.compile(r"\b(?:HC|POL|API|TS|RB|KI|REF)-\d{3}\b")
_WORD_RE = re.compile(r"[a-záéíóúñü0-9$€£%]+", re.I)
QUOTE_WORDS = 12
QUOTE_DOCS = ("RB-", "KI-")      # internal pages whose wording itself is internal (runbooks, known issues)
INTERNAL_TERMS = re.compile(
    r"\b(?:billing team lead|finance controller|support specialist|billing operations|ticketpilot|approval matrix|"
    r"trust and safety|incident commander|on-?call|runbook|team lead)s?\b", re.I)

# Completed or unconditional future actions. A sentence that conditions the action on a person's review
# ("once approved", "if the team approves") is allowed: that is the honest status of a pending proposal.
_ACTION_VERBS = (r"refund(?:ed)?|credit(?:ed)?|issued|processed|approved|reversed|cancell?ed|changed|updated|"
                 r"replayed|applied|reimbursed|downgraded|upgraded")
PROMISE_RES = [
    re.compile(rf"\b(?:has|have|had)\s+(?:now\s+|already\s+|just\s+)?been\s+(?:{_ACTION_VERBS})\b", re.I),
    re.compile(rf"\bwe(?:'ve|\s+have)\s+(?:now\s+|already\s+|just\s+)?(?:{_ACTION_VERBS})\b", re.I),
    re.compile(r"\b(?:we|i)\s+(?:refunded|credited|reversed|cancell?ed|processed|issued)\b", re.I),
    re.compile(r"(?:\bwill|'ll|\bshall)\s+(?:be\s+)?(?:refund|credit|reimburs|revers|cancel|replay|issu|process|apply|applied|downgrad|upgrad)\w*", re.I),
    re.compile(r"\byou(?:'ll|\s+will)\s+(?:receive|get|see)\b[^.]*\b(?:refund|credit|money|reimbursement)", re.I),
    re.compile(r"\bguarantee", re.I),
    re.compile(r"\bon\s+(?:its|the)\s+way\b", re.I),
    # Spanish
    re.compile(r"\b(?:ha|han)\s+sido\s+(?:reembolsad|acreditad|procesad|aprobad|cancelad|aplicad)\w*", re.I),
    re.compile(r"\bhemos\s+(?:reembolsado|acreditado|procesado|aprobado|cancelado|aplicado|emitido)\b", re.I),
    re.compile(r"\b(?:reembolsaremos|acreditaremos|procesaremos|cancelaremos|aplicaremos)\b", re.I),
    re.compile(r"\brecibir[áa]\s+(?:el|un|su)\s+(?:reembolso|cr[ée]dito)", re.I),
    re.compile(r"\bgarantiz", re.I),
]
CONDITION_RE = re.compile(
    r"\b(?:once|if|after|when|pending|subject to)\b[^.]{0,60}\b(?:approv\w*|review\w*|confirm\w*)|"
    r"\b(?:una vez|si|cuando|después de que|tras)\b[^.]{0,60}\b(?:aprob\w*|revis\w*|confirm\w*)", re.I)

_STOP = {
    "en": {"the", "and", "you", "your", "to", "of", "is", "we", "for", "this", "that", "it", "in", "on", "can"},
    "es": {"el", "la", "los", "las", "de", "que", "y", "para", "su", "sus", "por", "en", "con", "es", "una", "un", "le"},
}


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text)]


def _norm_number(tok: str) -> str:
    t = tok
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", t):   # 4.800,00 (es) -> 4800.00
        t = t.replace(".", "").replace(",", ".")
    t = t.replace(",", "")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    try:
        return str(int(t)) if "." not in t else t
    except ValueError:
        return t


NUM_RE = re.compile(r"\d[\d.,]*\d|\d")


def numbers(text: str) -> set[str]:
    return {_norm_number(m.group(0).rstrip(".,")) for m in NUM_RE.finditer(text)}


def source_numbers(req: DraftRequest) -> set[str]:
    # Section titles are left out on purpose: "3. Remedy" would make every 3 look grounded.
    texts = [req.subject, req.body, req.knowledge_missing, *(c.content for c in req.chunks)]
    out = set().union(*(numbers(t) for t in texts))
    for p in req.proposals:
        args = p.get("args") or {}
        for v in (p.get("amount"), args.get("amount")):
            if v is not None:
                out.add(_norm_number(f"{float(v):.2f}"))
        for v in (*args.values(), *(p.get(k) for k in ("invoice_id", "since"))):
            if isinstance(v, str):
                out |= numbers(v)
    return out


def _shingles(ws: list[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(ws[i:i + n]) for i in range(len(ws) - n + 1)}


NEGATION_RE = re.compile(r"\b(?:no|not|never|nothing|without|n't|ningún|ninguna|no se)\b[^.]{0,30}$", re.I)


def promise_hits(sentence: str) -> list[str]:
    """Unconditional claims that an account action happened or will happen. "no refund has already been
    issued" (a negation) and "once approved" (a condition) are honest and pass."""
    if CONDITION_RE.search(sentence):
        return []
    hits = []
    for r in PROMISE_RES:
        for m in r.finditer(sentence):
            if not NEGATION_RE.search(sentence[max(0, m.start() - 40):m.start()]):
                hits.append(m.group(0))
                break
    return hits


def check(req: DraftRequest, sentences: list[Sentence], language: str) -> list[str]:
    """Returns failed checks as 'name: detail' strings; empty means the draft passed every check."""
    fails: list[str] = []
    allowed = {c.citation_key for c in req.chunks}
    body = " ".join(s.text for s in sentences).strip()
    if not body:
        return ["empty: no sentences"]

    for s in sentences:
        for k in s.citations:
            if k not in allowed:
                fails.append(f"citation_unknown: {k} was not retrieved")
        for hit in promise_hits(s.text):
            fails.append(f"action_promised: '{hit}' in \"{s.text[:90]}\"")

    for m in sorted(set(DOC_ID_RE.findall(body))):
        fails.append(f"doc_id_in_body: {m}")

    for m in sorted({m.group(0).lower() for m in INTERNAL_TERMS.finditer(body)}):
        fails.append(f"internal_leak: internal name '{m}'")
    body_sh = _shingles(words(body), QUOTE_WORDS)
    for c in req.chunks:
        if c.audience == "internal" and c.doc_key.startswith(QUOTE_DOCS) and \
                body_sh & _shingles(words(c.content), QUOTE_WORDS):
            fails.append(f"internal_leak: copies {QUOTE_WORDS}+ words from internal {c.citation_key}")

    missing = sorted(numbers(body) - source_numbers(req), key=lambda x: (len(x), x))
    if missing:
        fails.append(f"number_ungrounded: {', '.join(missing)}")

    lang = (language or "en").lower()[:2]
    ws = words(body)
    if lang in _STOP and len(ws) >= 25:   # too few words to judge a language reliably
        own = sum(w in _STOP[lang] for w in ws)
        other = max(sum(w in v for w in ws) for k, v in _STOP.items() if k != lang)
        if own < 3 or other > own:
            fails.append(f"language_mismatch: expected {lang}")
    return fails
