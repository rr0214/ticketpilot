"""Agent identity + per-tool permissions for the MCP server (config/mcp_policy.yaml).

Deliberately small: a YAML allowlist, loaded and validated at start, checked in code on every call, every denial
audited. Production alternative rejected for now: an external policy engine (OPA / OpenFGA) behind real identity
(OAuth 2.1 client credentials from an IdP like Keycloak or Okta, per the MCP authorization spec). That is the right
move once there are remote (HTTP) clients, many tenants or policy owners outside engineering. With one local stdio
client it would add a service to run and a network hop per call while protecting nothing more.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

POLICY_PATH = Path(__file__).resolve().parents[1] / "config" / "mcp_policy.yaml"


class PolicyError(Exception):
    """The policy file is unsafe or malformed: the server must not start."""


@dataclass(frozen=True)
class ClientPolicy:
    identity: Optional[str]
    tools: frozenset[str]
    max_runs: int
    known: bool

    def allows(self, tool: str) -> bool:
        return tool in self.tools

    def denial(self, tool: str) -> str:
        if not self.known:
            return (f"Denied: this connector has no identity TicketPilot recognizes "
                    f"({self.identity or 'TICKETPILOT_MCP_CLIENT is not set'}), so it may call no tools. "
                    "Set TICKETPILOT_MCP_CLIENT in the client's MCP config to a client in config/mcp_policy.yaml.")
        return (f"Denied: client '{self.identity}' is not allowed to call {tool} (config/mcp_policy.yaml). "
                "The attempt was recorded in the audit trail.")


def load(path: Path = POLICY_PATH, identity: Optional[str] = None, exposed: Optional[set[str]] = None) -> ClientPolicy:
    """Validate the whole file, then return the policy for this server's identity (default deny)."""
    try:
        doc = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as e:
        raise PolicyError(f"cannot read {path}: {e}") from e
    never = set(doc.get("never_allowed") or [])
    clients = doc.get("clients") or {}
    if not never:
        raise PolicyError("never_allowed is empty: the money and messaging floor must be explicit")
    for name, c in clients.items():
        tools = set(c.get("tools") or [])
        if tools & never:
            raise PolicyError(f"client '{name}' lists never-allowed tools {sorted(tools & never)}")
        if exposed is not None and tools - exposed:
            raise PolicyError(f"client '{name}' lists tools the server does not have {sorted(tools - exposed)}")
        if int(c.get("max_runs", 0)) < 0:
            raise PolicyError(f"client '{name}' has a negative max_runs")
    identity = identity if identity is not None else os.environ.get("TICKETPILOT_MCP_CLIENT")
    c = clients.get(identity or "")
    if c is None:
        return ClientPolicy(identity, frozenset(), 0, known=False)
    return ClientPolicy(identity, frozenset(c.get("tools") or []), int(c.get("max_runs", 0)), known=True)
