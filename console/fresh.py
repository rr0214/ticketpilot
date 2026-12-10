"""Keep the console's helper modules in step with the code on disk.

Streamlit re-runs app.py on every interaction, but Python caches imported modules. When a hosted app pulls new code
(Streamlit Community Cloud does this on every push to main), app.py runs the new version while `data` can still be
the old module from before the push. That is how the PR 20 merge crashed the hosted console with
`AttributeError: module 'data' has no attribute 'kill_switches'`. fresh() re-imports a module whenever its file
changed since it was loaded, so app.py and its helpers always come from the same commit.
"""
from __future__ import annotations

import importlib
from pathlib import Path
from types import ModuleType


def fresh(mod: ModuleType) -> ModuleType:
    stamp = Path(mod.__file__).stat().st_mtime_ns
    if getattr(mod, "_tp_loaded_mtime", None) != stamp:
        mod = importlib.reload(mod)
        mod._tp_loaded_mtime = stamp
    return mod
