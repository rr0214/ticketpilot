"""One trace per ticket: ticket -> agent.triage, with eval ids and GenAI token attributes; no ticket text in spans."""
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agents.triage.agent import TriageAgent
from shared import tracing

from .test_agent_offline import CFG, fake_client, resp, sample

EXPORTER = InMemorySpanExporter()
_p = TracerProvider()
_p.add_span_processor(SimpleSpanProcessor(EXPORTER))
trace.set_tracer_provider(_p)  # first registration wins for the whole test session


def test_span_tree_and_attributes():
    EXPORTER.clear()
    agent = TriageAgent(client=fake_client(resp=resp(sample())), config=CFG)
    with tracing.ticket_span(None, eval_run_id="run1", golden_id="GS-021"):
        r = agent.triage("Charged twice", "SECRET-BODY card 4242 4242 4242 4242", "billing_admin")
    spans = {s.name: s for s in EXPORTER.get_finished_spans()}
    root, child, llm = spans["ticket"], spans["agent.triage"], spans["chat claude-haiku-5-5"]
    assert child.parent.span_id == root.context.span_id and llm.parent.span_id == child.context.span_id
    assert root.attributes["ticketpilot.eval_run_id"] == "run1" and root.attributes["ticketpilot.golden_id"] == "GS-021"
    assert child.attributes["gen_ai.agent.name"] == "triage"
    assert llm.attributes["gen_ai.request.model"] == "claude-haiku-5-5"
    assert llm.attributes["gen_ai.usage.input_tokens"] == 1300 and llm.attributes["gen_ai.usage.output_tokens"] == 80
    assert llm.attributes["gen_ai.usage.cache_read.input_tokens"] == 1200 and llm.attributes["gen_ai.usage.cost"] > 0
    assert llm.attributes["langfuse.observation.type"] == "generation"
    assert child.attributes["ticketpilot.triage.category"] == "billing_dispute"
    assert r.trace_id == format(root.context.trace_id, "032x")
    for s in spans.values():  # metadata only: the ticket text never lands in a span
        assert not any("SECRET-BODY" in str(v) or "4242" in str(v) for v in s.attributes.values())


def test_error_marks_span():
    EXPORTER.clear()
    agent = TriageAgent(client=fake_client(resp=resp(None, stop="refusal")), config=CFG)
    agent.triage("s", "b")
    for name in ("agent.triage", "chat claude-haiku-5-5"):
        (span,) = [s for s in EXPORTER.get_finished_spans() if s.name == name]
        assert span.status.status_code.name == "ERROR"


def test_experiment_link_and_public_content_for_evals():
    EXPORTER.clear()
    agent = TriageAgent(client=fake_client(resp=resp(sample())), config=CFG)
    exp = {"id": "exp1", "name": "triage-run1", "dataset_id": "ds1", "item_id": "golden_v1-GS-021"}
    with tracing.ticket_span(None, public=True, content=True, experiment=exp, golden_id="GS-021"):
        agent.triage("Charged twice", "FICTIONAL-BODY", "billing_admin")
    spans = {s.name: s for s in EXPORTER.get_finished_spans()}
    root = spans["ticket"]
    assert root.attributes["langfuse.trace.public"] is True
    assert root.attributes["langfuse.experiment.item.id"] == "golden_v1-GS-021"
    assert root.attributes["langfuse.experiment.item.root_observation_id"] == format(root.context.span_id, "016x")
    for s in spans.values():  # experiment ids ride on every span
        assert s.attributes["langfuse.experiment.id"] == "exp1"
    assert "FICTIONAL-BODY" in spans["agent.triage"].attributes["langfuse.observation.input"]
    assert "billing_dispute" in spans["agent.triage"].attributes["langfuse.observation.output"]


def test_langfuse_host_prefers_host_then_base_url(monkeypatch):
    from shared.tracing import langfuse_host

    monkeypatch.delenv("LANGFUSE_HOST", raising=False)
    monkeypatch.delenv("LANGFUSE_BASE_URL", raising=False)
    assert langfuse_host() == "https://cloud.langfuse.com"
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://us.cloud.langfuse.com/")
    assert langfuse_host() == "https://us.cloud.langfuse.com"
    monkeypatch.setenv("LANGFUSE_HOST", "https://eu.example")
    assert langfuse_host() == "https://eu.example"
