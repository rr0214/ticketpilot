"""The gateway's four rules, with fake models: no network, no cost."""
from types import SimpleNamespace as NS

import anthropic
import httpx2
import pytest

from agents.triage.agent import TriageAgent
from shared import gateway, llm
from shared.gateway import Breaker, ModelGateway
from tests.triage.test_agent_offline import sample

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-6"


def status(code):
    r = httpx2.Response(code, request=httpx2.Request("POST", "https://x"))
    return anthropic.APIStatusError(f"http {code}", response=r, body=None)


def timeout():
    return anthropic.APITimeoutError(request=httpx2.Request("POST", "https://x"))


def reply(stop="end_turn", parsed=None):
    return NS(parsed_output=parsed, stop_reason=stop, usage=NS(
        input_tokens=1000, output_tokens=100, cache_creation_input_tokens=0, cache_read_input_tokens=0))


class Models:
    """answers: model -> exception to raise, or response to return."""
    def __init__(self, **answers):
        self.answers = {HAIKU: answers["haiku"], SONNET: answers.get("sonnet", reply())}
        self.calls, self.messages = [], self

    def parse(self, **kw):
        self.calls.append(kw)
        a = self.answers[kw["model"]]
        if isinstance(a, Exception):
            raise a
        return a

    create = parse

    @property
    def called(self):
        return [c["model"] for c in self.calls]


@pytest.fixture(autouse=True)
def _on():
    gateway.failover_on()
    yield
    gateway.failover_on()


def gw(m, breaker=None):
    return ModelGateway("triage", llm.model_config("triage"), client=m, breaker=breaker)


def ask(g):
    return g.parse(model=HAIKU, max_tokens=600, thinking={"type": "disabled"}, output_config={"effort": "low"}, messages=[])


# ---- rule 1: switch only when the model did not answer
@pytest.mark.parametrize("err", [timeout(), status(429), status(500), status(529), status(404)], ids=str)
def test_unavailable_model_switches(err):
    m = Models(haiku=err)
    r = ask(gw(m))
    assert m.called == [HAIKU, SONNET] and r.model == SONNET and r.failover


@pytest.mark.parametrize("err", [status(400), status(401), status(403)], ids=str)
def test_our_own_mistake_does_not_switch(err):
    m = Models(haiku=err)
    with pytest.raises(anthropic.APIStatusError):
        ask(gw(m))
    assert m.called == [HAIKU]


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_a_refusal_or_bad_answer_is_never_shopped_to_another_model(stop):
    m = Models(haiku=reply(stop))
    r = TriageAgent(client=m).triage("s", "b")
    assert m.called == [HAIKU] and r.decision is None and stop in r.error


# ---- the switch itself
def test_backup_uses_its_own_settings_and_its_own_price():
    m = Models(haiku=status(529))
    r = ask(gw(m))
    kw = m.calls[1]
    assert kw["thinking"] == {"type": "adaptive"} and kw["max_tokens"] == 4000   # Sonnet rejects "disabled"
    assert r.cost_usd == pytest.approx((1000 * 2.00 + 100 * 10.00) / 1e6)       # not Haiku's 0.10 / 0.50


def test_both_down_fails_closed_to_a_person():
    m = Models(haiku=status(529), sonnet=status(529))
    r = TriageAgent(client=m).triage("s", "b")
    assert m.called == [HAIKU, SONNET] and r.decision is None and r.error


def test_agent_records_who_answered_and_why():
    m = Models(haiku=status(529), sonnet=reply(parsed=sample()))
    r = TriageAgent(client=m).triage("Charged twice", "Refund $480 please", "billing_admin")
    assert r.decision.category == "billing_dispute"
    assert r.model == SONNET and "529" in r.failover


def test_orchestrator_step_shows_failover_only_when_it_happened():
    from orchestrator.pipeline import Step
    from shared.llm import Usage
    a = ("triage", "agent:triage", SONNET, Usage(), 0.0, 1, "ok")
    assert "failover" not in Step(*a).as_dict() and Step(*a, failover="x").as_dict()["failover"] == "x"


# ---- rule 2: no untested backup
def test_agent_without_a_passing_backup_fails_closed():
    cfg = llm.model_config("investigation")
    assert cfg["backup"]["eval"] is None and llm.backup_config(cfg) is None
    m = Models(haiku=status(529))
    with pytest.raises(anthropic.APIStatusError):
        ModelGateway("investigation", cfg, client=m).create(model=HAIKU, max_tokens=10, messages=[])
    assert m.called == [HAIKU]


# ---- rule 3: circuit breaker
def test_breaker_skips_a_dead_model_then_tests_it_again():
    now = [0.0]
    m, b = Models(haiku=status(529)), Breaker(2, 60, clock=lambda: now[0])
    g = gw(m, b)
    ask(g); ask(g)
    m.calls.clear()
    assert ask(g).failover == "circuit open" and m.called == [SONNET]   # no wait on the dead model
    now[0], m.answers[HAIKU] = 61.0, reply()
    m.calls.clear()
    assert ask(g).model == HAIKU and ask(g).model == HAIKU and m.called == [HAIKU, HAIKU]   # recovered


def test_only_one_call_tests_a_dead_model():
    now = [0.0]
    b = Breaker(1, 60, clock=lambda: now[0])
    b.failed(HAIKU)
    now[0] = 61.0
    assert [b.allows(HAIKU) for _ in range(3)] == [True, False, False]


# ---- rule 4: evals never switch
def test_eval_mode_reports_the_failure():
    gateway.failover_off()
    m = Models(haiku=status(529))
    with pytest.raises(anthropic.APIStatusError):
        ask(gw(m))
    assert m.called == [HAIKU]


def test_bake_off_of_a_named_model_never_switches():
    g = ModelGateway("triage", llm.model_config("triage"), model="claude-sonnet-5-5", client=Models(haiku=reply()))
    assert g.backup is None
