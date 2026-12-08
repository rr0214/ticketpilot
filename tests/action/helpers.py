"""Shared builders: golden rows, packs and hand-written model outputs (no model calls)."""
import json
from pathlib import Path

from agents.action.evidence import FixtureLedger
from agents.action.schema import ActionArgs, ActionOutput, Proposal

ROOT = Path(__file__).resolve().parents[2]
ROWS = {json.loads(l)["id"]: json.loads(l) for l in (ROOT / "data/golden_v1/golden_v1.jsonl").read_text().splitlines() if l}
LEDGER = FixtureLedger()


def pack(gid):
    return LEDGER.pack(ROWS[gid])


def args(**kw):
    base = {k: None for k in ActionArgs.model_fields}
    return ActionArgs(**{**base, **kw})


def prop(tool, ev, cites, **kw):
    return Proposal(tool=tool, args=args(**kw), evidence_ids=ev, policy_citations=cites, rationale="test")


def out(*proposals, decision="propose"):
    return ActionOutput(decision=decision, proposals=list(proposals), missing_evidence=[], rationale="test")


def refund_021(**override):
    kw = dict(invoice_id="INV-20431", payment_id="py_5521_03", amount=480.0, currency="usd")
    kw.update(override)
    return prop("refund", ["py_5521_02", "py_5521_03"], ["POL-004§3"], **kw)
