"""Ingestion + hybrid search against the real schema (no model calls). Skips when no database is reachable."""
import pytest

psycopg = pytest.importorskip("psycopg")


@pytest.fixture(scope="module")
def retriever():
    from shared.db import connect
    try:
        connect().close()
    except psycopg.OperationalError:
        pytest.skip("no database")
    from agents.knowledge.agent import HybridRetriever
    from agents.knowledge.ingest import ingest
    from shared import llm
    cfg = llm.model_config("knowledge")
    ingest(cfg=cfg)
    return HybridRetriever(cfg)


def test_ingest_is_idempotent(retriever):
    from agents.knowledge.ingest import ingest
    s = ingest()
    assert s["embedded"] == 0 and s["skipped"] == s["docs"]


def test_superseded_never_retrievable(retriever):
    cands, _ = retriever.search("What is the refund window? 90 days?", n=200)
    assert cands and not any(c.doc_key == "POL-002" for c in cands)
    unfiltered, _ = retriever.search("What is the refund window? 90 days?", n=200, include_superseded=True)
    assert any(c.doc_key == "POL-002" for c in unfiltered)  # the filter is doing the work, not luck


def test_hybrid_finds_duplicate_charge_policy(retriever):
    cands, _ = retriever.search("We were charged $480 twice for the same invoice. Please refund the duplicate.")
    top = [c.citation_key for c in cands[:5]]
    assert "POL-004§2" in top or "POL-004§3" in top
    assert all(c.keyword_rank or c.vector_rank for c in cands)


def test_audience_filter(retriever):
    cands, _ = retriever.search("refund policy", audiences=("customer",))
    assert cands and all(c.audience == "customer" for c in cands)


def test_pins_return_every_current_section(retriever):
    pins = retriever.pinned(["POL-010"])
    assert [c.citation_key for c in pins][:2] == ["POL-010§1", "POL-010§2"]
