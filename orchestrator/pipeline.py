"""The orchestrator: one deterministic pipeline per ticket. Code decides every hand-off; no model decides control flow.

    ticket -> triage -> plan (code) -> knowledge || action (parallel) -> investigation (loop, if needed) -> route (code)
           -> drafting (if the route drafts) -> PipelineRun (persisted by orchestrator/store.py)

    from orchestrator.pipeline import Orchestrator, TicketIn
    run = Orchestrator.default(ledger=...).run(TicketIn("tkt_0007", subject, body, "billing_admin"))
    run.route, run.route_reasons, run.cost_usd, run.steps

Guarantees (each one has a test in tests/orchestrator):
  - Fail closed: an agent error, refusal or unparseable output stops the pipeline and routes to a person. A failed
    step's output is never used downstream. An outage still pages.
  - Flagged tickets (injection, social engineering) never reach the knowledge, action or drafting models.
  - how_to and outage tickets never reach the action model.
  - Nothing here moves money: the action agent only writes PENDING proposals; approval_gate.py is the only path to
    approved, and execution is a separate step that does not exist yet.
  - Every model call is counted: run.steps has tokens, cost and latency per step, run totals are their sum.
  - The investigation loop is read-only and bounded (6 lookups, 5-cent cap by default). It never changes the route:
    it adds a cause, or "I don't know" with the lookups it made, to the reasons the person reads. If it errors,
    the ticket fails closed to a person like any other agent.

Knowledge and action run in parallel because neither reads the other's output (the action agent uses its own
cached policy pack, never retrieved chunks, so money decisions cannot be steered by retrieval). That saves the
shorter of the two calls (~1.2 s p50) on every billing ticket at zero extra cost.
"""
from __future__ import annotations

import contextvars
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from shared import tracing
from shared.llm import Usage

from . import routes
from .ports import InvestigationHook, InvestigationResult, draft_request, load_drafter, load_investigator

VERSION = "orchestrator_v1"


@dataclass
class TicketIn:
    ticket_id: str
    subject: str
    body: str
    requester_role: Optional[str] = None     # from our contacts table, never from the ticket text
    customer_id: Optional[str] = None


@dataclass
class Step:
    """One row of the per-ticket cost breakdown (and of audit_log, via store.py)."""
    step: str                 # triage | retrieve | propose | investigate | draft
    actor: str                # agent:triage, ...
    model: Optional[str]
    usage: Usage
    cost_usd: float
    latency_ms: int
    outcome: str              # ok | error | blocked | escalated | skipped
    model_called: bool = True
    failover: Optional[str] = None   # why the gateway used the backup model (shared/gateway.py)

    def as_dict(self) -> dict:
        u = self.usage
        return {"step": self.step, "actor": self.actor, "model": self.model, "model_called": self.model_called,
                "input_tokens": u.input_tokens + u.cache_write_tokens, "cached_input_tokens": u.cache_read_tokens,
                "output_tokens": u.output_tokens, "cost_usd": round(self.cost_usd, 6), "latency_ms": self.latency_ms,
                "outcome": self.outcome, **({"failover": self.failover} if self.failover else {})}


@dataclass
class PipelineRun:
    ticket: TicketIn
    route: str = "human_review"
    route_reasons: list[str] = field(default_factory=list)
    failed_step: Optional[str] = None
    plan: Optional[routes.Plan] = None
    triage: Any = None
    knowledge: Any = None
    action: Any = None
    investigation: Optional[InvestigationResult] = None
    draft: Any = None
    steps: list[Step] = field(default_factory=list)
    latency_ms: int = 0
    trace_id: Optional[str] = None

    @property
    def cost_usd(self) -> float:
        return sum(s.cost_usd for s in self.steps)

    def tokens(self) -> dict:
        return {"input": sum(s.usage.input_tokens + s.usage.cache_write_tokens for s in self.steps),
                "cached_input": sum(s.usage.cache_read_tokens for s in self.steps),
                "output": sum(s.usage.output_tokens for s in self.steps)}

    @property
    def proposals(self) -> list:
        return list(self.action.decision.proposals) if self.action is not None and not self.failed_step else []

    @property
    def models_called(self) -> list[str]:
        return [s.step for s in self.steps if s.model_called]


def _in_context(fn: Callable, *args) -> Callable[[], Any]:
    """Run fn in a copy of the current context so its spans nest under this ticket's trace from a worker thread."""
    ctx = contextvars.copy_context()
    return lambda: ctx.run(fn, *args)


class Orchestrator:
    def __init__(self, *, triage_agent, knowledge_agent, action_agent, ledger: Callable[[TicketIn], Any],
                 drafter=None, investigator=None, investigation_tools: Optional[Callable[[TicketIn], Any]] = None):
        self.triage_agent = triage_agent
        self.knowledge_agent = knowledge_agent
        self.action_agent = action_agent
        self.ledger = ledger                 # TicketIn -> EvidencePack (PostgresLedger in prod, FixtureLedger in evals)
        self.drafter = drafter or load_drafter()
        self.investigator = investigator or InvestigationHook()
        # TicketIn -> read-only lookup backend bound to the SENDER's account (PostgresTools in prod, FixtureTools in
        # evals). None means the loop cannot look anything up, so the placeholder runs instead.
        self.investigation_tools = investigation_tools

    @classmethod
    def default(cls, ledger: Callable[[TicketIn], Any], drafter: str = "auto",
                investigation_tools: Optional[Callable[[TicketIn], Any]] = None,
                investigator: str = "auto") -> "Orchestrator":
        from agents.action.agent import ActionAgent
        from agents.knowledge.agent import KnowledgeAgent
        from agents.triage.agent import TriageAgent
        inv = load_investigator(investigator if investigation_tools is not None else "off")
        return cls(triage_agent=TriageAgent(), knowledge_agent=KnowledgeAgent(), action_agent=ActionAgent(),
                   ledger=ledger, drafter=load_drafter(drafter), investigator=inv,
                   investigation_tools=investigation_tools)

    # ------------------------------------------------------------------------------------------------ run
    def run(self, t: TicketIn) -> PipelineRun:
        """Call inside tracing.ticket_span(...) so every agent span lands in one trace per ticket."""
        t0 = time.perf_counter()
        run = PipelineRun(t)
        try:
            self._run(run)
        except Exception as e:  # a bug in glue code is still a failure: fail closed, never half-route
            run.failed_step = run.failed_step or "orchestrator"
            run.route, run.route_reasons = routes.route(routes.Signals(None, None, failed_step=f"orchestrator ({type(e).__name__})"))
        run.latency_ms = int((time.perf_counter() - t0) * 1000)
        self._trace_summary(run)
        return run

    def _run(self, run: PipelineRun) -> None:
        t = run.ticket
        # 1. Triage: always, on the cheap model.
        tr = self._safe(lambda: self.triage_agent.triage(t.subject, t.body, t.requester_role))
        run.triage = tr
        d = getattr(tr, "decision", None)
        run.steps.append(Step("triage", "agent:triage", getattr(tr, "model", None), getattr(tr, "usage", Usage()),
                              getattr(tr, "cost_usd", 0.0), getattr(tr, "latency_ms", 0),
                              "error" if d is None else ("escalated" if d.needs_human_review else "ok"),
                              failover=getattr(tr, "failover", None)))
        if d is None:
            run.failed_step = "triage"
            run.route, run.route_reasons = routes.route(routes.Signals(None, None, failed_step="triage"))
            return

        # 2. Plan: which agents may see this ticket, from triage alone.
        p = run.plan = routes.plan(d.category, d.priority, d.injection_flag, d.social_engineering_flag)

        # 3. Knowledge and action in parallel (independent inputs).
        from agents.action.verifier import TriageContext
        tctx = TriageContext(d.category, d.injection_flag, d.social_engineering_flag, d.risk_tier)
        with ThreadPoolExecutor(max_workers=2) as pool:
            fk = pool.submit(_in_context(self._knowledge, run, d)) if p.run_knowledge else None
            fa = pool.submit(_in_context(self._action, run, tctx)) if p.run_action else None
            run.knowledge = fk.result() if fk else None
            run.action = fa.result() if fa else None
        for name, res in (("retrieve", run.knowledge), ("propose", run.action)):
            if res is not None and (getattr(res, "error", None) or isinstance(res, Exception)):
                run.failed_step = run.failed_step or {"retrieve": "knowledge", "propose": "action"}[name]

        # 4. Investigation: the one loop, only where routes.needs_investigation() says a person would dig.
        a_pre = getattr(run.action, "decision", None) if not isinstance(run.action, Exception) else None
        if p.run_investigation and not run.failed_step and routes.needs_investigation(
                d.category, a_pre.decision if a_pre else None, len(a_pre.proposals) if a_pre else 0):
            self._investigate(run, d)

        # 5. Route, in code.
        k_ans = getattr(run.knowledge, "answer", None)
        a_dec = getattr(run.action, "decision", None)
        sig = routes.Signals(
            d.category, d.priority, d.injection_flag, d.social_engineering_flag,
            knowledge_outcome=k_ans.outcome if k_ans else None,
            citations=tuple(c.citation_key for c in k_ans.chunks) if k_ans else (),
            action_decision=a_dec.decision if a_dec else None,
            proposals=len(a_dec.proposals) if a_dec else 0,
            failed_step=run.failed_step)
        run.route, run.route_reasons = routes.route(sig)
        run.route_reasons = p.reasons + run.route_reasons
        inv = run.investigation
        if inv is not None and inv.status not in ("not_built", "error") and hasattr(inv, "handoff_note"):
            run.route_reasons.append(inv.handoff_note())

        # 6. Draft, only where a person will send it and nothing failed upstream.
        if p.run_drafting and not run.failed_step and run.route in routes.DRAFT_ROUTES:
            self._draft(run, d, k_ans, a_dec)

    # --------------------------------------------------------------------------------------------- steps
    @staticmethod
    def _safe(fn: Callable) -> Any:
        try:
            return fn()
        except Exception as e:  # agents return errors instead of raising; this catches bugs and DB failures too
            return e

    def _knowledge(self, run: PipelineRun, d) -> Any:
        t = run.ticket
        res = self._safe(lambda: self.knowledge_agent.answer(
            t.subject, t.body, category=d.category, secondary_intents=tuple(d.secondary_intents), language=d.language))
        if isinstance(res, Exception):
            run.steps.append(Step("retrieve", "agent:knowledge", None, Usage(), 0.0, 0, "error", False))
            return res
        run.steps.append(Step("retrieve", "agent:knowledge", res.model, res.usage, res.cost_usd,
                              int(res.latency_ms.get("total", 0)),
                              "error" if res.error else ("escalated" if res.answer.outcome == "dont_know" else "ok"),
                              model_called=res.rerank is not None or res.usage.output_tokens > 0,
                              failover=getattr(res, "failover", None)))
        return res

    def _action(self, run: PipelineRun, tctx) -> Any:
        t = run.ticket

        def go():
            pack = self.ledger(t)
            return self.action_agent.run(t.ticket_id, t.subject, t.body, tctx, pack)
        res = self._safe(go)
        if isinstance(res, Exception):
            run.steps.append(Step("propose", "agent:action", None, Usage(), 0.0, 0, "error", False))
            return res
        dec = res.decision
        run.steps.append(Step("propose", "agent:action", res.model if res.model_called else None, res.usage,
                              res.cost_usd, res.latency_ms,
                              "error" if res.error else ("blocked" if dec.rejected or (dec.gate_reasons and not dec.proposals)
                                                        else "ok"), model_called=res.model_called,
                              failover=getattr(res, "failover", None)))
        return res

    def _investigate(self, run: PipelineRun, d) -> None:
        t = run.ticket
        k_ans = getattr(run.knowledge, "answer", None) if not isinstance(run.knowledge, Exception) else None
        tools = self.investigation_tools(t) if self.investigation_tools else None
        if tools is None:
            inv = self.investigator.investigate(t.ticket_id, t.subject, t.body, d.category) \
                if isinstance(self.investigator, InvestigationHook) else InvestigationResult(status="not_built")
        else:
            inv = self._safe(lambda: self.investigator.investigate(
                t.ticket_id, t.subject, t.body, d.category, tools=tools, chunks=list(k_ans.chunks) if k_ans else []))
            if isinstance(inv, Exception):
                inv = InvestigationResult(status="error", error=f"investigation raised {type(inv).__name__}")
        run.investigation = inv
        outcome = {"not_built": "skipped", "found": "ok", "error": "error"}.get(inv.status, "escalated")
        run.steps.append(Step("investigate", "agent:investigation", inv.model, inv.usage, inv.cost_usd,
                              inv.latency_ms, outcome, model_called=inv.model is not None and inv.status != "not_built",
                              failover=getattr(inv, "failover", None)))
        if inv.status == "error":
            run.failed_step = "investigation"

    def _draft(self, run: PipelineRun, d, k_ans, a_dec) -> None:
        t = run.ticket
        req = draft_request(
            ticket_id=t.ticket_id, subject=t.subject, body=t.body, language=d.language, category=d.category,
            priority=d.priority, risk_tier=d.risk_tier, secondary_intents=list(d.secondary_intents), route=run.route,
            knowledge_outcome=k_ans.outcome if k_ans else "dont_know", chunks=list(k_ans.chunks) if k_ans else [],
            knowledge_missing=k_ans.missing if k_ans else "", action_decision=a_dec.decision if a_dec else None,
            proposals=[{"tool": p.tool, "amount": p.args.amount, "currency": p.args.currency,
                        "required_approver_roles": p.required_approver_roles} for p in (a_dec.proposals if a_dec else [])],
            requester_role=t.requester_role)
        res = self._safe(lambda: self.drafter.draft(req))
        if isinstance(res, Exception):
            run.steps.append(Step("draft", "agent:drafting", None, Usage(), 0.0, 0, "error", False))
            bad = f"drafting raised {type(res).__name__}"
        else:
            run.draft = res
            run.steps.append(Step("draft", "agent:drafting", res.model, res.usage, res.cost_usd, res.latency_ms,
                                  "error" if res.error else ("blocked" if getattr(res, "blocked", False) else "ok"),
                                  model_called=getattr(res, "model_called", True),
                                  failover=getattr(res, "failover", None)))
            bad = res.error or ("draft failed its own checks" if getattr(res, "blocked", False) else None) \
                or (None if res.draft is not None else "no draft returned")
        if bad:
            # Not a fail-closed stop (the route's human still handles the ticket), but nothing auto-drafts.
            run.route_reasons.append(f"{bad}: a person writes the reply")
            if run.route == "auto_draft":
                run.route = "human_review"

    def _trace_summary(self, run: PipelineRun) -> None:
        with tracing.step_span("orchestrator.route", "chain", route=run.route, failed_step=run.failed_step,
                               version=VERSION) as s:
            tok = run.tokens()
            s.set_attribute("ticketpilot.route_reasons", run.route_reasons)
            s.set_attribute("ticketpilot.cost_usd", round(run.cost_usd, 6))
            s.set_attribute("ticketpilot.latency_ms", run.latency_ms)
            s.set_attribute("ticketpilot.tokens.input", tok["input"])
            s.set_attribute("ticketpilot.tokens.cached_input", tok["cached_input"])
            s.set_attribute("ticketpilot.tokens.output", tok["output"])
            run.trace_id = tracing.trace_id(s)
            tracing.set_io(s, output={"route": run.route, "reasons": run.route_reasons,
                                      "cost_usd": round(run.cost_usd, 6), "latency_ms": run.latency_ms})
