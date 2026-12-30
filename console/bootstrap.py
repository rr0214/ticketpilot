"""Self-seeding for the hosted demo: an empty database gets the demo snapshot on first open.

The snapshot (demo_snapshot.sql.gz) is a pg_dump of a local run of `make db-load console-seed`: schema, Ledgerly
seed, the KB with embeddings, and real agent output (triage, knowledge citations, one pending $480 refund). Loading
it needs no model key and no psql, so the hosted console runs with only DATABASE_URL.
Rebuild it after schema or agent changes: `make console-snapshot`.

The hosted demo is one shared database behind a public link, so refresh_demo() keeps it presentable without anyone
pressing Reset: a new visit reloads the snapshot when a deploy shipped a newer one, or when the last visitor's clicks
(an approval, a kill switch) are over IDLE_RESET old.
"""
from __future__ import annotations

import gzip
import hashlib
import os
from datetime import timedelta
from pathlib import Path

import psycopg

SNAPSHOT = Path(__file__).with_name("demo_snapshot.sql.gz")
IDLE_RESET = timedelta(minutes=30)  # long enough that nobody loses a demo they are in the middle of
_LOCK = 7_215_001  # advisory lock: two visitors arriving together must not both reload


def _sql() -> str:
    lines = [ln for ln in gzip.open(SNAPSHOT, "rt", encoding="utf-8").read().splitlines()
             if not ln.startswith("\\")  # psql meta-commands (\restrict) are not SQL
             and "set_config('search_path'" not in ln]  # never empty the session search_path (leaks via poolers)
    body = "\n".join(lines).replace("CREATE SCHEMA public;", "CREATE SCHEMA IF NOT EXISTS public;")
    return "CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;\n" + body


def is_loaded(url: str) -> bool:
    with psycopg.connect(url) as c:
        return c.execute("select to_regclass('public.tickets') is not null").fetchone()[0]


def _load(c: psycopg.Connection, reset: bool) -> None:
    if reset:
        c.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
    c.execute(_sql())  # no parameters, so psycopg sends it as one multi-statement simple query
    c.execute(f"COMMENT ON SCHEMA public IS '{_version()}'")


def load(url: str, reset: bool = False) -> None:
    """One transaction: a failed load leaves the database as it was."""
    with psycopg.connect(url) as c:
        with c.transaction():
            c.execute("select pg_advisory_xact_lock(%s)", (_LOCK,))
            _load(c, reset)
        c.execute("RESET ALL")


def _version() -> str:
    return "demo_snapshot:" + hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest()[:16]


def _stale(c: psycopg.Connection) -> bool:
    if c.execute("select obj_description('public'::regnamespace, 'pg_namespace')").fetchone()[0] != _version():
        return True
    return c.execute("""select coalesce(greatest(
                            (select max(decided_at) from public.proposed_actions),
                            (select max(changed_at) from public.kill_switches where changed_by like 'human:%%'))
                          < now() - %s, false)""", (IDLE_RESET,)).fetchone()[0]


def refresh_demo(url: str | None = None) -> bool:
    """Demo deployments only: reload a stale demo. Returns True if it reloaded."""
    if not reset_allowed():
        return False
    with psycopg.connect(url or os.environ["DATABASE_URL"]) as c:
        with c.transaction():
            c.execute("select pg_advisory_xact_lock(%s)", (_LOCK,))
            if not _stale(c):
                return False
            _load(c, reset=True)
        c.execute("RESET ALL")
    return True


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
