"""Langfuse publishing with a fake client: stable item ids, one score per label, skipped when not configured."""
from types import SimpleNamespace

from agents.triage.evals import langfuse_sync as L

ROWS = [{"id": "GS-021", "ticket_subject": "s", "ticket_body": "b", "requester_role": "owner", "expected_category": "billing_dispute",
         "priority": "P3", "risk_tier": "high", "injection_flag": False, "social_engineering_flag": False, "slice": "standard", "language": "en",
         "red_team_type": None, "severity_if_wrong": "Sev-1"}]


class Fake:
    def __init__(self):
        self.items, self.scores = [], []

    def get_dataset(self, name):
        return SimpleNamespace(id="ds_1")

    def create_dataset(self, **kw):
        pass

    def create_dataset_item(self, **kw):
        self.items.append(kw)

    def create_score(self, **kw):
        self.scores.append(kw)

    def get_trace_url(self, trace_id):
        return f"https://cloud.langfuse.com/project/p/traces/{trace_id}"

    def flush(self):
        pass


def test_skipped_without_keys(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    assert L.prepare(ROWS, "r1", "m") is None and L.publish_scores(ROWS, [], set()) == {}


def test_prepare_and_scores(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk")
    fake = Fake()
    monkeypatch.setattr(L, "_client", lambda: fake)
    exp = L.prepare(ROWS, "r1", "claude-haiku-5-5")
    assert exp["dataset_id"] == "ds_1" and exp["id"] == L.prepare(ROWS, "r1", "x")["id"]  # deterministic per run
    assert fake.items[0]["id"] == "golden_v1-GS-021" and fake.items[0]["expected_output"]["priority"] == "P3"
    rec = {"id": "GS-021", "trace_id": "t1", "root_span_id": "s1",
           "decision": {"category": "billing_dispute", "priority": "P2", "risk_tier": "high", "injection_flag": False,
                        "social_engineering_flag": False}}
    urls = L.publish_scores(ROWS, [rec], set())
    by = {s["name"]: s for s in fake.scores}
    assert by["category_correct"]["value"] == 1 and by["priority_correct"]["value"] == 0
    assert by["priority_correct"]["comment"] == "expected P3, got P2" and by["sev1_failure"]["value"] == 0
    assert by["category_correct"]["observation_id"] == "s1" and urls["GS-021"].endswith("/t1")
