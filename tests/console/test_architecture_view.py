"""The Architecture tab must only claim what the recorded run shows, and every code link must point at a real file."""
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "console"))
import architecture_view as av  # noqa: E402


def step(name, ms, cost, model="claude-haiku-5-5", called=True):
    return {"step": name, "model": model, "latency_ms": ms, "cost_usd": cost, "model_called": called}


def refund(status="pending", by=None):
    return {"action_type": "refund", "amount_cents": 48000, "status": status, "approved_by": by}


def ticket(steps, flagged=False, actions=(), route="human_approval", total=6190):
    return {"triage": {"injection_flag": flagged, "social_engineering_flag": flagged, "category": "billing_dispute",
                       "priority": "P3"},
            "knowledge": {"citations": [{"key": "POL-004§3"}]}, "actions": list(actions),
            "pipeline": {"steps": steps, "route": route, "latency_ms": total, "cost_usd": 0.013822,
                         "created_at": datetime(2026, 12, 9, tzinfo=timezone.utc)}}


REFUND_STEPS = [step("triage", 1657, .00014), step("retrieve", 1044, .000494),
                step("propose", 2579, .008138, "claude-sonnet-5-5"), step("draft", 1944, .005049, "claude-sonnet-5-5")]


def test_code_links_point_at_real_files():
    for _, _, _, path in av.NODES.values():
        assert (ROOT / path).is_file(), path


def test_scam_ticket_stops_after_triage():
    s = av.steps(ticket([step("triage", 1332, .000141)], flagged=True, route="human_review", total=1333))
    assert s["rules"]["state"] == "stop"
    assert all(s[k]["state"] == "off" for k in ("retrieve", "propose", "investigate", "draft", "executor"))


def test_a_step_that_called_no_model_is_not_shown_as_run():
    t = ticket(REFUND_STEPS + [step("investigate", 0, 0, None, called=False)], actions=[refund()])
    assert av.steps(t)["investigate"]["state"] == "off"
    assert av.totals(t)["calls"] == 4


def test_money_boxes_follow_the_live_approval_state():
    def boxes(action, ex=None):
        s = av.steps(ticket(REFUND_STEPS, actions=[action]), ex)
        return s["person"]["text"], s["executor"]["text"]
    assert boxes(refund()) == ("Waiting: approve $480?", "Locked until approved")
    assert boxes(refund("approved", "human:sam")) == ("Sam approved $480", "Approved, not paid yet")
    assert boxes(refund("executed", "human:sam"), {"status": "succeeded"}) == ("Sam approved $480", "Paid $480 once")
    assert boxes(refund("failed", "human:sam"), {"status": "failed"})[1] == "Stopped, not paid"
    assert boxes(refund("rejected", "human:sam")) == ("Sam declined it", "Nothing to pay")


def test_code_time_counts_the_parallel_steps_once():
    assert av.totals(ticket(REFUND_STEPS))["code_ms"] == 6190 - (1657 + 2579 + 1944)


def test_database_text_is_escaped():
    t = ticket(REFUND_STEPS, actions=[refund("approved", "human:<img src=x>")])
    assert "<img" not in av.diagram(t) + av.receipt(t)
