"""Agent identity + tool permissions (config/mcp_policy.yaml). No database, no model calls."""
import pytest

pytest.importorskip("mcp")

from mcp_server import policy, server  # noqa: E402

EXPOSED = server.EXPOSED


def _write(tmp_path, body):
    p = tmp_path / "p.yaml"
    p.write_text(body)
    return p


def test_the_shipped_policy_is_valid_and_desktop_cannot_approve():
    p = policy.load(identity="claude-desktop", exposed=EXPOSED)
    assert p.known and p.allows("run_pipeline") and p.allows("get_ticket")
    for t in ("approve_action", "decline_action", "execute_action", "send_reply"):
        assert not p.allows(t)


def test_viewer_is_read_only_with_no_model_budget():
    p = policy.load(identity="viewer", exposed=EXPOSED)
    assert p.allows("get_ticket") and not p.allows("run_pipeline") and p.max_runs == 0


@pytest.mark.parametrize("who", [None, "", "claude-desktop-pro", "admin"])
def test_unknown_identity_is_default_deny(who, monkeypatch):
    monkeypatch.delenv("TICKETPILOT_MCP_CLIENT", raising=False)
    p = policy.load(identity=who, exposed=EXPOSED)
    assert not p.known and not any(p.allows(t) for t in EXPOSED)


def test_server_refuses_to_start_if_anyone_is_granted_a_money_tool(tmp_path):
    bad = _write(tmp_path, "never_allowed: [approve_action]\nclients:\n  x:\n    tools: [get_ticket, approve_action]\n")
    with pytest.raises(policy.PolicyError, match="never-allowed"):
        policy.load(bad, identity="x", exposed=EXPOSED)


def test_server_refuses_to_start_on_unknown_tools_or_missing_floor(tmp_path):
    with pytest.raises(policy.PolicyError, match="does not have"):
        policy.load(_write(tmp_path, "never_allowed: [send_reply]\nclients:\n  x:\n    tools: [get_tickt]\n"),
                    identity="x", exposed=EXPOSED)
    with pytest.raises(policy.PolicyError, match="never_allowed"):
        policy.load(_write(tmp_path, "clients:\n  x:\n    tools: [get_ticket]\n"), identity="x", exposed=EXPOSED)


class _AuditSink:
    """Stands in for a DB connection: records what server._audit writes."""
    autocommit = True

    def __init__(self):
        self.rows = []

    def execute(self, sql, params=()):
        if "insert into audit_log" in sql:
            self.rows.append(params)
        return self

    def fetchone(self):
        return None

    def rollback(self):
        pass

    def close(self):
        pass


def test_denied_call_is_audited_and_the_tool_never_runs(monkeypatch):
    monkeypatch.setattr(server, "_policy", policy.load(identity="viewer", exposed=EXPOSED))
    sink, ran = _AuditSink(), []
    out = server._call_dict(None, "run_pipeline", {"ticket_id": "tkt_0002"}, lambda c: ran.append(1),
                            ticket_id="tkt_0002", conn_factory=lambda: sink)
    assert "Denied" in out["denied"] and ran == []
    (row,) = sink.rows
    assert row[2] == "mcp_tool" and row[3] == "mcp:viewer" and row[11] == "blocked"
    assert '"permission": "denied"' in row[12] and '"tool": "run_pipeline"' in row[12]


def test_unidentified_client_is_audited_as_unidentified(monkeypatch):
    monkeypatch.setattr(server, "_policy", policy.load(identity="who-knows", exposed=EXPOSED))
    sink = _AuditSink()
    out = server._call_dict(None, "list_tickets", {}, lambda c: {}, conn_factory=lambda: sink)
    assert "no identity" in out["denied"] and sink.rows[0][3] == "mcp:unidentified"
