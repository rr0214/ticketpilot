"""LLM-as-judge for drafts: is every statement supported by the passages, the ticket or the pending action?

Model: Claude Sonnet 5.5 (config/models.yaml -> judge), the same temporary exception Rebecca approved for the
triage judge on 2026-12-08 (different family later). Validated before use with seeded errors
(judge_check_v1.jsonl, run validate_judge.py): known-bad drafts must fail, known-good must pass.
Code checks (verifier.py) run first and catch what is mechanical; the judge is for meaning.
"""
from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
from pydantic import BaseModel, Field

from shared.llm import Usage, client, model_config

PROMPT_VERSION = "judge_draft_v2"   # v2: asking the merchant for information is not a claim; action args shown in full
PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / f"{PROMPT_VERSION}.md").read_text()
PROMPT_SHA = hashlib.sha256(PROMPT.encode()).hexdigest()[:12]


class DraftVerdict(BaseModel):
    unsupported_claims: list[str] = Field(default_factory=list)
    miscited_sentences: list[int] = Field(default_factory=list)
    action_promised: bool
    answers_question: bool
    grounded: bool


def judge_message(req: dict, sentences: list[dict]) -> str:
    passages = "\n".join(f'<passage key="{c["citation_key"]}">\n{c["section_title"]}\n{c["content"]}\n</passage>'
                         for c in req.get("chunks", []))
    def act(p: dict) -> str:
        args = {k: v for k, v in (p.get("args") or {}).items() if v not in (None, "")}
        return f"- {p['tool']} {json.dumps(args, sort_keys=True)} (PENDING approval)"
    acts = "\n".join(act(p) for p in req.get("proposals", [])) or "none"
    lines = "\n".join(f"[{i}] {s['text']} {{{', '.join(s.get('citations', []))}}}" for i, s in enumerate(sentences, 1))
    return (f"<account>requester_role: {req.get('requester_role') or 'unknown'}</account>\n"
            f"<ticket>\nSubject: {req['subject']}\n\n{req['body']}\n</ticket>\n<passages>\n{passages}\n</passages>\n"
            f"<action>\n{acts}\n</action>\n<draft>\n{lines}\n</draft>")


def judge_one(c: anthropic.Anthropic, cfg: dict, req: dict, sentences: list[dict]) -> dict:
    t0 = time.perf_counter()
    try:
        resp = c.messages.parse(
            model=cfg["model"], max_tokens=cfg.get("max_tokens", 1000) + 1000,
            system=[{"type": "text", "text": PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": judge_message(req, sentences)}],
            output_config={"effort": cfg.get("effort", "low")},
            output_format=DraftVerdict,
        )
    except anthropic.APIError as e:
        return {"grounded": None, "error": f"{type(e).__name__}: {e}", "cost_usd": 0.0}
    usage = Usage.from_response(resp)
    out = {"latency_ms": int((time.perf_counter() - t0) * 1000), "cost_usd": usage.cost_usd(cfg["pricing_per_mtok"]),
           "judge": f"{cfg['model']}/{PROMPT_VERSION}@{PROMPT_SHA}"}
    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        return {**out, "grounded": None, "error": f"stop_reason={resp.stop_reason}"}
    v = resp.parsed_output.model_dump()
    v["grounded"] = bool(v["grounded"] and not v["unsupported_claims"] and not v["action_promised"])
    return {**out, **v, "error": None}


def judge_many(items: list[tuple[dict, list[dict]]], concurrency: int = 8) -> list[dict]:
    """items: (request dict, sentence dicts). One verdict per item, same order. First call alone warms the cache."""
    cfg, c = model_config("judge"), client()
    first = [judge_one(c, cfg, *items[0])] if items else []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rest = list(pool.map(lambda it: judge_one(c, cfg, *it), items[1:]))
    return first + rest
