"""Outage drill: make one model answer 529 (overloaded) to every call, leave every other model real.

The fake answer is injected at the HTTP layer, so the real SDK retries, backoff and timeouts run and the measured
delay is what a customer's ticket would see. Drill code only: nothing in the live path imports this file.
"""
from __future__ import annotations

import json

import anthropic
import httpx2

from shared import llm


class OutageClient(anthropic.DefaultHttpxClient):
    down: str = ""

    def send(self, request, **kw):
        if json.loads(request.content or b"{}").get("model") == self.down:
            return httpx2.Response(529, request=request, json={
                "type": "error", "error": {"type": "overloaded_error", "message": "outage drill"}})
        return super().send(request, **kw)


def simulate_outage(model: str) -> None:
    real = llm.client

    def client(max_retries: int = 3) -> anthropic.Anthropic:
        http = OutageClient()
        http.down = model
        return real(max_retries).with_options(http_client=http)

    llm.client = client
