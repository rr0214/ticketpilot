"""Self-seeding for the hosted demo: an empty database gets the demo snapshot on first open.

The snapshot (demo_snapshot.sql.gz) is a pg_dump of a local run of `make db-load console-seed`: schema, Ledgerly
seed, the KB with embeddings, and real agent output (triage, knowledge citations, one pending $480 refund). Loading
it needs no model key and no psql, so the hosted console runs with only DATABASE_URL.
Rebuild it after schema or agent changes: `make console-snapshot`.
"""
from __future__ import annotations

import gzip
import os
from pathlib import Path

import psycopg

SNAPSHOT = Path(__file__).with_name("demo_snapshot.sql.gz")


def _sql() -> str:
    lines = [ln for ln in gzip.open(SNAPSHOT, "rt", encoding="utf-8").read().splitlines()
             if not ln.startswith("\\")  # psql meta-commands (\restrict) are not SQL
             and "set_config('search_path'" not in ln]  # never empty the session search_path (leaks via poolers)
    body = "\n".join(lines).replace("CREATE SCHEMA public;", "CREATE SCHEMA IF NOT EXISTS public;")
    return "CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;\n" + body


def is_loaded(url: str) -> bool:
    with psycopg.connect(url) as c:
        return c.execute("select to_regclass('public.tickets') is not null").fetchone()[0]


def load(url: str, reset: bool = False) -> None:
    """One transaction: a failed load leaves the database as it was."""
    with psycopg.connect(url) as c:
        with c.transaction():
            if reset:
                c.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
            c.execute(_sql())  # no parameters, so psycopg sends it as one multi-statement simple query
        c.execute("RESET ALL")


def ensure(url: str | None = None) -> bool:
    """Load the snapshot if the database is empty. Returns True if it loaded."""
    url = url or os.environ["DATABASE_URL"]
    if is_loaded(url):
        return False
    load(url)
    return True


def reset_allowed() -> bool:
    """Only a deployment that opts in (secret TICKETPILOT_DEMO_RESET = "1") shows the reset button."""
    return os.environ.get("TICKETPILOT_DEMO_RESET") == "1"
