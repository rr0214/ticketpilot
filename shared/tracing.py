"""OpenTelemetry tracing for every agent and the orchestrator. Vendor-neutral: spans leave via OTLP.

Shape of a trace (one per ticket):
    ticket                         root span: ticket id, or eval run id + golden id during evals
      agent.triage                 one span per agent step: prompt version, labels, guardrail overrides
        chat claude-haiku-5-5      one span per model call, GenAI semantic conventions:
                                   gen_ai.request.model, gen_ai.usage.input/output tokens, cache tokens,
                                   gen_ai.usage.cost, latency

audit_log stays the durable record (append-only, in Postgres). Traces are for observability and for
sharing: they can be sampled, expire or be switched off without losing anything the business depends on.

Where spans go (config only, no code change to switch backends):
    LANGFUSE_PUBLIC_KEY + LANGFUSE_SECRET_KEY set  -> Langfuse's OTLP endpoint at LANGFUSE_HOST, else
                                                      LANGFUSE_BASE_URL (the name Langfuse's UI shows),
                                                      else https://cloud.langfuse.com
    else OTEL_EXPORTER_OTLP_ENDPOINT set           -> any OTLP backend (Phoenix, Jaeger, Honeycomb, ...)
    TICKETPILOT_TRACING=console                    -> stdout, for debugging
    TICKETPILOT_TRACING=off, or nothing configured -> spans still exist (trace ids still link eval rows and
                                                      audit rows) but nothing is exported

Content: metadata only by default, so prompts and ticket text never reach the trace store. Eval runs on the
fictional golden set turn content on (input = ticket, output = labels) so a shared trace is readable.
"""
from __future__ import annotations

import base64
import contextvars
import json
import os
from contextlib import contextmanager
from typing import Any, Iterator, Optional

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace import Span, Status, StatusCode  # noqa: F401 (re-exported for agents)

TRACER_NAME = "ticketpilot"
_provider: Optional[TracerProvider] = None
# Attributes copied onto every span of the current ticket (Langfuse reads experiment ids from each span).
_inherited: contextvars.ContextVar[dict] = contextvars.ContextVar("ticketpilot_inherited", default={})
_content: contextvars.ContextVar[bool] = contextvars.ContextVar("ticketpilot_content", default=False)


def langfuse_host() -> str:
    """LANGFUSE_HOST first, then LANGFUSE_BASE_URL (what Langfuse's own setup screen labels it), then EU cloud.
    Accepting both names means a copy-paste from the Langfuse UI just works; the region must match the keys."""
    host = os.environ.get("LANGFUSE_HOST") or os.environ.get("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com"
    return host.rstrip("/")


def exporter_mode() -> str:
    if os.environ.get("TICKETPILOT_TRACING"):
        return os.environ["TICKETPILOT_TRACING"]
    if os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"):
        return "langfuse"
    return "otlp" if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT") else "off"


def _otlp_exporter(mode: str):
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    if mode == "langfuse":
        host = langfuse_host()
        token = base64.b64encode(f"{os.environ['LANGFUSE_PUBLIC_KEY']}:{os.environ['LANGFUSE_SECRET_KEY']}".encode()).decode()
        return OTLPSpanExporter(endpoint=f"{host}/api/public/otel/v1/traces",
                                headers={"Authorization": f"Basic {token}", "x-langfuse-ingestion-version": "4"})
    # Standard OTEL_EXPORTER_OTLP_* env vars (endpoint, headers) are read by the exporter itself.
    base = os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"].rstrip("/")
    return OTLPSpanExporter(endpoint=f"{base}/v1/traces")


def init_tracing(service_name: str = "ticketpilot") -> TracerProvider:
    """Register the global tracer provider once, before the first model call."""
    global _provider
    if _provider is not None:
        return _provider
    mode = exporter_mode()
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    if mode in ("langfuse", "otlp"):
        provider.add_span_processor(BatchSpanProcessor(_otlp_exporter(mode)))
    elif mode == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    _provider = provider
    return provider


def shutdown() -> None:
    """Flush buffered spans (end of a CLI run or eval)."""
    if _provider is not None:
        _provider.force_flush()


def tracer() -> trace.Tracer:
    return trace.get_tracer(TRACER_NAME)


def trace_id(span: Optional[Span] = None) -> Optional[str]:
    ctx = (span or trace.get_current_span()).get_span_context()
    return format(ctx.trace_id, "032x") if ctx.is_valid else None


def span_id(span: Span) -> str:
    return format(span.get_span_context().span_id, "016x")


def _start(name: str, attrs: dict) -> Any:
    return tracer().start_as_current_span(name, attributes={**_inherited.get(), **attrs})


def _json(v: Any) -> str:
    return v if isinstance(v, str) else json.dumps(v, default=str)


def set_io(span: Span, input: Any = None, output: Any = None) -> None:
    """Record input/output only when content is on for this ticket (eval runs on fictional data), and always
    PII-redacted: even fictional card numbers must never sit in plain text in a public trace."""
    if not _content.get():
        return
    from .redact import redact

    if input is not None:
        span.set_attribute("langfuse.observation.input", redact(_json(input)))
    if output is not None:
        span.set_attribute("langfuse.observation.output", redact(_json(output)))


@contextmanager
def ticket_span(ticket_id: Optional[str], *, name: str = "ticket", public: bool = False, content: bool = False,
                experiment: Optional[dict] = None, tags: Optional[list[str]] = None, **attrs) -> Iterator[Span]:
    """Root span for one ticket.

    experiment: {"id", "name", "dataset_id", "item_id"} links this trace to a Langfuse dataset run.
    attrs (eval_run_id, golden_id, ...) become ticketpilot.* attributes.
    """
    inherited: dict = {}
    if experiment:
        inherited = {"langfuse.experiment.id": experiment["id"], "langfuse.experiment.name": experiment["name"],
                     "langfuse.experiment.dataset.id": experiment["dataset_id"]}
    tok_i, tok_c = _inherited.set(inherited), _content.set(content)
    try:
        root_attrs = {"langfuse.trace.name": name, "langfuse.trace.public": public, "langfuse.observation.type": "chain"}
        if tags:
            root_attrs["langfuse.trace.tags"] = tags
        if ticket_id:
            root_attrs["ticketpilot.ticket_id"] = ticket_id
        root_attrs.update({f"ticketpilot.{k}": v for k, v in attrs.items() if v is not None})
        with _start(name, root_attrs) as span:
            if experiment:
                span.set_attribute("langfuse.experiment.item.id", experiment["item_id"])
                span.set_attribute("langfuse.experiment.item.root_observation_id", span_id(span))
                if "expected_output" in experiment:
                    span.set_attribute("langfuse.experiment.item.expected_output", _json(experiment["expected_output"]))
            yield span
    finally:
        _inherited.reset(tok_i)
        _content.reset(tok_c)


@contextmanager
def agent_span(agent: str, model: str, prompt_version: str) -> Iterator[Span]:
    """One span per agent step, named agent.<name>."""
    with _start(f"agent.{agent}", {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.agent.name": agent,
        "ticketpilot.prompt_version": prompt_version,
        "langfuse.observation.type": "agent",
    }) as span:
        yield span


@contextmanager
def llm_span(model: str, *, max_tokens: int, prompt_version: str) -> Iterator[Span]:
    """One span per model call (GenAI semantic conventions). We own this span instead of the SDK's beta
    auto-instrumentation so it carries cost, and so each call is counted exactly once in usage dashboards."""
    with _start(f"chat {model}", {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "anthropic",
        "gen_ai.request.model": model,
        "gen_ai.request.max_tokens": max_tokens,
        "langfuse.observation.type": "generation",
        "langfuse.observation.prompt.name": prompt_version.split("@")[0],
        "ticketpilot.prompt_version": prompt_version,
    }) as span:
        yield span


def record_llm_result(span: Span, *, usage, cost_usd: float, latency_ms: int, response_model: Optional[str] = None,
                      stop_reason: Optional[str] = None, error: Optional[str] = None) -> None:
    span.set_attribute("gen_ai.usage.input_tokens", usage.input_tokens + usage.cache_write_tokens + usage.cache_read_tokens)
    span.set_attribute("gen_ai.usage.output_tokens", usage.output_tokens)
    span.set_attribute("gen_ai.usage.cache_read.input_tokens", usage.cache_read_tokens)
    span.set_attribute("gen_ai.usage.cache_creation.input_tokens", usage.cache_write_tokens)
    span.set_attribute("gen_ai.usage.cost", round(cost_usd, 8))
    span.set_attribute("ticketpilot.latency_ms", latency_ms)
    if response_model:
        span.set_attribute("gen_ai.response.model", response_model)
    if stop_reason:
        span.set_attribute("gen_ai.response.finish_reasons", [stop_reason])
    if error:
        span.set_status(Status(StatusCode.ERROR, error))


@contextmanager
def step_span(name: str, observation_type: str = "span", **attrs) -> Iterator[Span]:
    """A non-LLM step inside an agent (retrieval, embedding, a tool call). observation_type follows Langfuse's
    types (span, retriever, embedding, tool) so the viewer renders it correctly; attrs become ticketpilot.*."""
    with _start(name, {"langfuse.observation.type": observation_type,
                       **{f"ticketpilot.{k}": v for k, v in attrs.items() if v is not None}}) as span:
        yield span
