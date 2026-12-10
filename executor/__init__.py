"""Executor: deterministic code (no model) that carries out human-approved actions exactly once.

See executor/README.md and executor/runner.py for the protocol (claim -> check -> pay -> record).
"""
from .runner import Executor, Outcome  # noqa: F401
