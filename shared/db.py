"""One Postgres connection helper for every agent and the orchestrator."""
from __future__ import annotations

import os

import psycopg

DEFAULT_URL = "postgresql://ticketpilot:ticketpilot@localhost:5432/ticketpilot"


def connect(url: str | None = None) -> psycopg.Connection:
    return psycopg.connect(url or os.environ.get("DATABASE_URL", DEFAULT_URL))
