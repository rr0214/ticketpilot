"""Model gateway: the one front door for every agent's model call.

    agent -> ModelGateway.parse/create -> primary model -> (only if it is unavailable) -> backup model
                                                        -> both down: raise, and the agent fails closed to a person

What it owns, so no agent has to: which model answers, when to switch to the backup, how long to wait, and what the
call cost at the price of the model that actually answered.

Four rules (each has a test in tests/gateway):
  1. Switch only when a model did not answer: timeout, connection error, 429, 5xx/529, or 404 (model retired).
     A bad request, a bad key, a refusal or a poor answer never switches. A second model must not be a way to shop
     for a different safety decision or to hide our own bug.
  2. No untested backup. An agent has a backup only if config/models.yaml names the eval run it passed. Without one,
     the agent fails closed to a person, exactly as before the gateway existed.
  3. After 2 failed calls in a row the primary is skipped for 60 s (circuit breaker), then one call tests it again.
     Otherwise every ticket in an outage would first wait for the broken model.
  4. Evals never switch. A Haiku score that Sonnet partly answered is a wrong number, so eval runners call
     failover_off() first.

The gateway is a module in the process, not a service: no extra network hop and nothing separate to go down.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

import anthropic
from opentelemetry import trace

from . import llm
from .llm import Usage

_failover_on = True


def failover_off() -> None:
    """Eval runs: a failed call must show up as a failed call, never as another model's answer."""
    global _failover_on
    _failover_on = False


def failover_on() -> None:
    global _failover_on
    _failover_on = True


def unavailable(e: Exception) -> bool:
    """True when the model did not answer, for a reason another model might not share."""
    if isinstance(e, anthropic.APIConnectionError):   # includes timeouts
        return True
    return isinstance(e, anthropic.APIStatusError) and (e.status_code in (404, 408, 429) or e.status_code >= 500)


class Breaker:
    """Per model: skip it for cooldown_s after `threshold` failed calls in a row, then let one call test it."""

    def __init__(self, threshold: int = 2, cooldown_s: float = 60, clock: Callable[[], float] = time.monotonic):
        self.threshold, self.cooldown_s, self.clock = threshold, cooldown_s, clock
        self._fails: dict[str, int] = {}
        self._retry_at: dict[str, float] = {}
        self._lock = threading.Lock()

    def allows(self, model: str) -> bool:
        with self._lock:
            at = self._retry_at.get(model)
            if at is None:
                return True
            if self.clock() < at:
                return False
            self._retry_at[model] = self.clock() + self.cooldown_s   # this caller is the test; others keep skipping
            return True

    def failed(self, model: str) -> None:
        with self._lock:
            self._fails[model] = self._fails.get(model, 0) + 1
            if self._fails[model] >= self.threshold:
                self._retry_at[model] = self.clock() + self.cooldown_s

    def answered(self, model: str) -> None:
        with self._lock:
            self._fails.pop(model, None)
            self._retry_at.pop(model, None)


_shared_breaker: Optional[Breaker] = None
_shared_lock = threading.Lock()


def shared_breaker() -> Breaker:
    """One breaker per process: when triage finds Haiku down, the knowledge agent skips it at once."""
    global _shared_breaker
    with _shared_lock:
        if _shared_breaker is None:
            g = llm.model_config("gateway")
            _shared_breaker = Breaker(g["breaker_failures"], g["breaker_cooldown_s"])
        return _shared_breaker


@dataclass
class Reply:
    resp: Any
    model: str                       # the model that answered
    usage: Usage
    cost_usd: float                  # at that model's price
    failover: Optional[str] = None   # why the primary did not answer; None on the normal path


class ModelGateway:
    def __init__(self, agent: str, cfg: dict, model: Optional[str] = None, client: Any = None,
                 breaker: Optional[Breaker] = None):
        self.agent, self.cfg = agent, cfg
        self.model = model or cfg["model"]
        self.settings = llm.model_config("gateway")
        # An explicit --model is a bake-off of that model, so it gets no backup.
        self.backup = llm.backup_config(cfg) if self.model == cfg["model"] else None
        self._client = client
        # A test's fake client gets its own breaker, so fake outages never leak into other tests.
        self._breaker = breaker or (Breaker() if client is not None else None)

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = llm.client()
        return self._client

    @property
    def breaker(self) -> Breaker:
        if self._breaker is None:
            self._breaker = shared_breaker()
        return self._breaker

    def parse(self, **request) -> Reply:
        return self._call("parse", request)

    def create(self, **request) -> Reply:
        return self._call("create", request)

    # ------------------------------------------------------------------------------------------------ internals
    def _call(self, method: str, request: dict) -> Reply:
        backup = self.backup if _failover_on else None
        if backup is None:
            return self._send(method, request, self.model, self.cfg, None, None)
        if not self.breaker.allows(self.model):
            reason = "circuit open"
        else:
            try:
                reply = self._send(method, request, self.model, self.cfg, None, self.settings)
                self.breaker.answered(self.model)
                return reply
            except anthropic.APIError as e:
                if not unavailable(e):
                    self.breaker.answered(self.model)   # it answered; the request or the key is the problem
                    raise
                self.breaker.failed(self.model)
                reason = f"{type(e).__name__} {getattr(e, 'status_code', '')}".strip()
        self._trace_switch(backup["model"], reason)
        return self._send(method, _for_backup(request, backup), backup["model"], backup, reason, self.settings)

    def _send(self, method: str, request: dict, model: str, cfg: dict, failover: Optional[str],
              limits: Optional[dict]) -> Reply:
        client = self.client
        if limits and hasattr(client, "with_options"):
            # With a backup waiting, give up on a model sooner than the SDK defaults (3 retries, 10 minutes).
            client = client.with_options(max_retries=limits["max_retries"], timeout=limits["timeout_s"])
        resp = getattr(client.messages, method)(**request)
        usage = Usage.from_response(resp)
        return Reply(resp, model, usage, usage.cost_usd(cfg["pricing_per_mtok"]), failover)

    def _trace_switch(self, to: str, reason: str) -> None:
        """The call's span must name the model that answered, or cost dashboards bill the wrong one."""
        span = trace.get_current_span()
        span.update_name(f"chat {to}")
        span.set_attribute("gen_ai.request.model", to)
        span.set_attribute("ticketpilot.gateway.primary_model", self.model)
        span.set_attribute("ticketpilot.gateway.failover", reason)


def _for_backup(request: dict, cfg: dict) -> dict:
    """Same prompt, same output schema, the backup's own settings (Sonnet rejects Haiku's thinking: disabled)."""
    r = {**request, "model": cfg["model"], "max_tokens": max(request["max_tokens"], cfg["max_tokens"])}
    r.pop("thinking", None)
    if cfg.get("thinking"):
        r["thinking"] = {"type": cfg["thinking"]}
    r["output_config"] = {**request.get("output_config", {}), "effort": cfg["effort"]}
    return r
