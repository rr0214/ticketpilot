"""Executor tests run against a throwaway database per test: Ledgerly commits on its own connection (like a real
payments API), so the usual roll-back-everything fixture cannot undo a refund. A template database is built once
per session (migrations + seed) and cloned per test in ~0.1 s. Skips when no Postgres is reachable."""
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

psycopg = pytest.importorskip("psycopg")
from shared.db import DEFAULT_URL  # noqa: E402

BASE_URL = os.environ.get("DATABASE_URL", DEFAULT_URL)
TEMPLATE = "tp_executor_template"


def _url(dbname: str) -> str:
    return psycopg.conninfo.make_conninfo(BASE_URL, dbname=dbname)


def _admin():
    return psycopg.connect(BASE_URL, autocommit=True)


@pytest.fixture(scope="session")
def template_db():
    try:
        admin = _admin()
    except psycopg.OperationalError:
        pytest.skip("no database")
    with admin:
        admin.execute(f"drop database if exists {TEMPLATE}")
        admin.execute(f"create database {TEMPLATE}")
    files = sorted((ROOT / "supabase" / "migrations").glob("*.sql")) + [ROOT / "supabase" / "seed.sql"]
    for f in files:
        subprocess.run(["psql", _url(TEMPLATE), "-v", "ON_ERROR_STOP=1", "-q", "-f", str(f)], check=True,
                       capture_output=True)
    yield TEMPLATE
    with _admin() as admin:
        admin.execute(f"drop database if exists {TEMPLATE}")


@pytest.fixture
def db_url(template_db):
    name = f"tp_exec_{uuid.uuid4().hex[:8]}"
    with _admin() as admin:
        admin.execute(f"create database {name} template {template_db}")
    yield _url(name)
    with _admin() as admin:
        admin.execute(f"drop database if exists {name} with (force)")


@pytest.fixture
def conn(db_url):
    c = psycopg.connect(db_url, autocommit=True)
    yield c
    c.close()
