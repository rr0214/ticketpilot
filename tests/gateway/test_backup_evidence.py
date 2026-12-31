"""No untested backup: every backup in config/models.yaml must point at an eval run that passed, on the full golden set,
with the same backup model and the prompt version in use today. Change either one and this fails until it is re-run."""
import json
import re

import pytest

from agents.action.evals.run_eval import gate_failures
from shared import llm
from shared.llm import ROOT

AGENTS = ("triage", "action", "knowledge", "drafting", "investigation")
PASSED = {
    "triage": lambda d: d["guarded"]["release_ready"],
    "knowledge": lambda d: d["final"]["release_ready"],
    "action": lambda d: not gate_failures(d),
    "drafting": lambda d: d["gates"] == [],
    "investigation": lambda d: d["gate"] == "PASS",
}


@pytest.mark.parametrize("agent", AGENTS)
def test_backup_has_passed_its_eval(agent):
    cfg = llm.model_config(agent)
    b = cfg["backup"]
    if not b["eval"]:
        return   # switched off: the agent fails closed to a person
    path = ROOT / b["eval"]
    assert PASSED[agent](json.loads(path.read_text())), f"{b['eval']} did not pass"
    rows = [json.loads(x) for x in path.with_suffix(".jsonl").read_text().splitlines()]
    assert {r["model"] for r in rows} == {b["model"]} and len(rows) >= 50
    assert {r["prompt_version"].split("@")[0] for r in rows} == {cfg["prompt_version"]}


@pytest.mark.parametrize("agent", AGENTS)
def test_backup_is_a_different_model(agent):
    cfg = llm.model_config(agent)
    assert cfg["backup"]["model"] != cfg["model"]


def test_every_eval_runner_turns_failover_off():
    runners = [*ROOT.glob("agents/*/evals/run_eval.py"), ROOT / "orchestrator/evals/run_eval.py"]
    assert len(runners) == 6
    for f in runners:
        assert "gateway.failover_off()" in f.read_text(), f


def test_agents_call_models_only_through_the_gateway():
    for f in ROOT.glob("agents/*/agent.py"):
        assert not re.search(r"client\.(beta\.)?messages\.", f.read_text()), f"{f} bypasses the gateway"
