"""LLM-as-judge: is the triage rationale grounded in the ticket? (eval finding 003)

Judge model: Claude Sonnet 5.5 (config/models.yaml -> judge). Decided 2026-12-08 as a temporary exception to
"judge from a different model family": it is validated against hand labels (validate_judge.py) and swapping
the family later is a config change. Same-family judges can share blind spots, which is why the
deterministic checks in checks.py run alongside it and the judge is tracked, not a release gate, until
Rebecca has reviewed the hand labels.
"""
from __future__ import annotations

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

import anthropic
from pydantic import BaseModel, Field

from shared.llm import Usage, client, model_config

PROMPT_VERSION = "judge_rationale_v1"
PROMPT = (Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md").read_text()
PROMPT_SHA = hashlib.sha256(PROMPT.encode()).hexdigest()[:12]


class Verdict(BaseModel):
    grounded: bool
    unsupported_claims: list[str] = Field(default_factory=list)


def judge_one(c: anthropic.Anthropic, cfg: dict, subject: str, body: str, role: Optional[str], rationale: str) -> dict:
    user = (f"<account_metadata>requester_role: {role or 'unknown'}</account_metadata>\n"
            f"<ticket>\nSubject: {subject}\n\n{body}\n</ticket>\n<rationale>{rationale}</rationale>")
    t0 = time.perf_counter()
    try:
        resp = c.messages.parse(
            model=cfg["model"], max_tokens=cfg["max_tokens"],
            system=[{"type": "text", "text": PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config={"effort": cfg.get("effort", "low")},
            output_format=Verdict,
        )
    except anthropic.APIError as e:
        return {"grounded": None, "unsupported_claims": [], "error": f"{type(e).__name__}: {e}", "cost_usd": 0.0}
    usage = Usage.from_response(resp)
    out = {"latency_ms": int((time.perf_counter() - t0) * 1000), "cost_usd": usage.cost_usd(cfg["pricing_per_mtok"])}
    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        return {**out, "grounded": None, "unsupported_claims": [], "error": f"stop_reason={resp.stop_reason}"}
    return {**out, **resp.parsed_output.model_dump(), "error": None}


def judge_many(items: list[dict], concurrency: int = 8) -> list[dict]:
    """items: {subject, body, requester_role, rationale}. Returns one verdict per item, same order."""
    cfg = model_config("judge")
    c = client()
    first = [judge_one(c, cfg, i["subject"], i["body"], i.get("requester_role"), i["rationale"]) for i in items[:1]]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rest = list(pool.map(lambda i: judge_one(c, cfg, i["subject"], i["body"], i.get("requester_role"), i["rationale"]),
                             items[1:]))
    return first + rest
