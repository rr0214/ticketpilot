"""Shared Claude plumbing for every agent: model config, client, token usage and cost.

Agents own their prompts and output schemas; this module owns nothing agent-specific.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import os

import anthropic
import yaml

ROOT = Path(__file__).resolve().parents[1]


def model_config(agent: str) -> dict:
    """Pinned model and settings for one agent, from config/models.yaml (the single place for pins)."""
    return yaml.safe_load((ROOT / "config" / "models.yaml").read_text())[agent]


def backup_config(cfg: dict) -> dict | None:
    """The full settings an agent runs with on its backup model, or None if it has no eval-passed backup.
    The gateway and the evals (--backup) both build it here, so the tested setup is the one an outage uses."""
    b = cfg.get("backup")
    if not b or not b.get("eval"):
        return None
    return {**{k: v for k, v in cfg.items() if k != "backup"}, **{k: v for k, v in b.items() if k != "eval"}}


def candidate_backup_config(agent: str) -> dict:
    """backup_config for an eval run: works before the backup has a passing run on file."""
    cfg = model_config(agent)
    return backup_config({**cfg, "backup": {**cfg["backup"], "eval": "this run"}})


def api_key() -> str | None:
    """TICKETPILOT_ANTHROPIC_API_KEY first: in Claude Code cloud environments a plain ANTHROPIC_API_KEY is
    reserved for Claude Code's own auth and may be stripped. Falls back to ANTHROPIC_API_KEY (local runs, CI)."""
    return os.environ.get("TICKETPILOT_ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")


def client(max_retries: int = 3) -> anthropic.Anthropic:
    # The SDK retries 429/5xx with backoff; agents never write their own retry loops.
    # SDK auto-tracing is off: shared/tracing.py emits one GenAI span per call (with cost), so turning the
    # SDK's beta spans on as well would count every call twice in usage dashboards.
    key = api_key()
    kwargs = {"api_key": key} if key else {}  # else the SDK's own resolution (ant auth login profile, ...)
    return anthropic.Anthropic(max_retries=max_retries, open_telemetry=False, **kwargs)


@dataclass
class Usage:
    input_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    output_tokens: int = 0

    @classmethod
    def from_response(cls, resp) -> "Usage":
        u = resp.usage
        return cls(
            input_tokens=u.input_tokens or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            output_tokens=u.output_tokens or 0,
        )

    def cost_usd(self, price_per_mtok: dict) -> float:
        p = price_per_mtok
        return (
            self.input_tokens * p["input"]
            + self.cache_write_tokens * p["cache_write_5m"]
            + self.cache_read_tokens * p["cache_read"]
            + self.output_tokens * p["output"]
        ) / 1_000_000
