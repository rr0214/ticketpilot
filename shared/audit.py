"""Append-only audit trail. Every agent step writes exactly one row: who, which model and prompt, tokens, cost, latency."""
from __future__ import annotations

import json
from typing import Optional

import psycopg

from .llm import Usage


def log_step(conn: psycopg.Connection, *, ticket_id: Optional[str], step: str, actor: str, model: Optional[str],
             prompt_version: Optional[str], usage: Usage, cost_usd: float, latency_ms: int, outcome: str = "ok",
             detail: Optional[dict] = None, proposed_action_id: Optional[int] = None) -> None:
    detail = {**(detail or {}), "cache_write_tokens": usage.cache_write_tokens}
    conn.execute(
        """insert into audit_log
             (ticket_id, proposed_action_id, step, actor, model, prompt_version, input_tokens,
              cached_input_tokens, output_tokens, cost_usd, latency_ms, outcome, detail)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (ticket_id, proposed_action_id, step, actor, model, prompt_version,
         usage.input_tokens + usage.cache_write_tokens, usage.cache_read_tokens, usage.output_tokens,
         round(cost_usd, 6), latency_ms, outcome, json.dumps(detail)),
    )
