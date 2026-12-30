"""Regression for the hosted-console crash after the PR 20 merge (2026-12-10): app.py was new, the cached `data`
module was old, so `data.kill_switches` raised AttributeError. fresh() must reload a module whose file changed."""
from __future__ import annotations

import os
import sys
import textwrap
from pathlib import Path

import pytest

CONSOLE = Path(__file__).resolve().parents[2] / "console"
sys.path.insert(0, str(CONSOLE))
from fresh import fresh  # noqa: E402


def _console_data():
    """console/data.py, by its package path: the repo root also has a `data/` package, so bare `import data` is wrong."""
    sys.path.insert(0, str(CONSOLE.parent))
    from console import data
    return data


def test_reloads_a_module_whose_file_changed(tmp_path, monkeypatch):
    mod_file = tmp_path / "tp_stale_data.py"
    mod_file.write_text("def inbox():\n    return []\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    import tp_stale_data as m  # the module as it was before the deploy
    m = fresh(m)
    assert not hasattr(m, "kill_switches")

    # the deploy: same file, new function (bump mtime so the change is visible even on coarse clocks)
    mod_file.write_text(textwrap.dedent("""
        def inbox():
            return []
        def kill_switches(conn):
            return [{"scope": "global", "engaged": False}]
    """))
    st = mod_file.stat()
    os.utime(mod_file, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))

    assert not hasattr(sys.modules["tp_stale_data"], "kill_switches")  # plain `import` would keep the stale one
    m = fresh(sys.modules["tp_stale_data"])
    assert m.kill_switches(None)[0]["scope"] == "global"


def test_unchanged_module_is_not_reloaded(tmp_path, monkeypatch):
    (tmp_path / "tp_steady.py").write_text("X = 1\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    import tp_steady
    a = fresh(tp_steady)
    assert fresh(a) is a and a._tp_loaded_mtime == (tmp_path / "tp_steady.py").stat().st_mtime_ns


def test_console_uses_only_data_functions_that_exist():
    """Every data.<name> app.py calls must exist in data.py, so a half-merged console fails here, not in prod."""
    import re
    data = _console_data()
    used = set(re.findall(r"\bdata\.([A-Za-z_]\w*)", (CONSOLE / "app.py").read_text()))
    missing = sorted(n for n in used - {"py"} if not hasattr(data, n))  # "data.py" in prose
    assert not missing, f"app.py calls data.{missing} which data.py does not define"


def test_kill_switch_reads_fail_soft_on_a_db_without_the_executor_tables():
    """Hosted Neon DBs created before PR 20 have no kill_switches table: the panel must hide, not crash."""
    data = _console_data()
    try:
        conn = data.connect()
    except Exception:  # noqa: BLE001
        pytest.skip("no database reachable")
    with conn:
        conn.execute("begin")  # DDL is transactional in Postgres: hide the tables, check, roll back
        if data.has_executor(conn):
            conn.execute("alter table action_executions rename to _tp_hidden_ae")
            conn.execute("alter table kill_switches rename to _tp_hidden_ks")
        assert data.has_executor(conn) is False
        assert data.kill_switches(conn) == []
        assert data.blocked_by(conn, "refund") is None
        assert data.execution(conn, 1) is None
        conn.execute("rollback")


def test_bare_data_import_is_not_the_console_module():
    """The root cause: with ROOT first on sys.path, `import data` is the repo-root package, not console/data.py."""
    import importlib
    sys.path.insert(0, str(CONSOLE.parent))
    root_data = importlib.import_module("data")
    assert not hasattr(root_data, "kill_switches")
    assert hasattr(_console_data(), "kill_switches")
    app = (CONSOLE / "app.py").read_text()
    assert "\nimport data " not in app and "from console import data" in app


def test_recovers_when_streamlit_dropped_the_module():
    """2026-12-30: a deploy made Streamlit remove console.data from sys.modules, while the `console` package still held
    the old copy. reload() then raised ImportError on every visit and the hosted app stayed down."""
    data = fresh(_console_data())
    data._tp_loaded_mtime = None  # the file changed in the deploy
    del sys.modules["console.data"]
    again = fresh(_console_data())
    assert again is sys.modules["console.data"]
    assert hasattr(again, "kill_switches")
