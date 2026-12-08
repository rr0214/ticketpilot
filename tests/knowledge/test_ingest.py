"""Chunking matches the KB's citation scheme, so golden labels and drafted citations resolve to real chunks."""
import json
import re

from agents.knowledge.ingest import load_kb
from shared.llm import ROOT


def keys():
    return {c.citation_key for d in load_kb() for c in d.chunks}


def test_every_label_resolves_to_a_chunk():
    k = keys()
    golden = [json.loads(l) for l in (ROOT / "data/golden_v1/golden_v1.jsonl").read_text().splitlines() if l.strip()]
    dev = [json.loads(l) for l in (ROOT / "agents/knowledge/evals/dev_set_v1.jsonl").read_text().splitlines() if l.strip()]
    for r in golden + dev:
        assert set(r["kb_primary_citations"]) <= k, r["id"]
    coverage = (ROOT / "kb/COVERAGE.md").read_text()
    assert set(re.findall(r"\b((?:HC|POL|API|TS|RB|KI|REF)-\d{3}§\d+)", coverage)) <= k


def test_chunks_carry_lifecycle_and_audience():
    docs = {d.key: d for d in load_kb()}
    assert docs["POL-002"].meta["status"] == "superseded" and docs["POL-002"].meta["superseded_by"] == "POL-001"
    assert docs["POL-004"].meta["audience"] == "internal"  # comment after the value is stripped
    c = docs["POL-004"].chunks[1]
    assert c.citation_key == "POL-004§2" and c.section_title.startswith("Duplicate charge handling: 2.")
    assert "POL-004" in c.embed_text("POL-004") and "## " not in c.content
