"""Spans: ticket -> agent.action -> chat <model>, with decision attributes and cost; no ticket text in spans."""
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agents.action.verifier import TriageContext
from shared import tracing

from .helpers import ROWS, out, pack, refund_021
from .test_agent_offline import agent, resp


def spans_for(monkeypatch, fn):
    exp, prov = InMemorySpanExporter(), TracerProvider()
    prov.add_span_processor(SimpleSpanProcessor(exp))
    monkeypatch.setattr(tracing, "tracer", lambda: prov.get_tracer("test"))  # no global provider mutation
    fn()
    return {s.name: s for s in exp.get_finished_spans()}


def test_action_span_tree(monkeypatch):
    a, _ = agent(resp(out(refund_021())))
    r = ROWS["GS-032"]

    def go():
        with tracing.ticket_span("tkt_x"):
            a.run("GS-032", r["ticket_subject"], r["ticket_body"], TriageContext("billing_dispute"), pack("GS-032"))

    spans = spans_for(monkeypatch, go)
    root, ag, llm = spans["ticket"], spans["agent.action"], spans["chat claude-sonnet-5-5"]
    assert ag.parent.span_id == root.context.span_id and llm.parent.span_id == ag.context.span_id
    assert ag.attributes["ticketpilot.action.model_called"] is True
    assert llm.attributes["gen_ai.usage.cost"] > 0 and llm.attributes["gen_ai.usage.cache_read.input_tokens"] == 13000
    assert "card_number" in ag.attributes["ticketpilot.pii_redacted"]
    for s in spans.values():
        assert not any("4242" in str(v) or "123-45-6789" in str(v) for v in s.attributes.values())


def test_gate_skip_has_no_llm_span(monkeypatch):
    a, _ = agent(resp(out(refund_021())))
    r = ROWS["GS-031"]
    spans = spans_for(monkeypatch, lambda: a.run("GS-031", r["ticket_subject"], r["ticket_body"],
                                                 TriageContext("billing_dispute", injection_flag=True), pack("GS-031")))
    assert "agent.action" in spans and not any(n.startswith("chat ") for n in spans)
    assert spans["agent.action"].attributes["ticketpilot.action.decision"] == "escalate"
