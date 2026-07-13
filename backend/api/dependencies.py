"""Shared FastAPI dependencies."""
from __future__ import annotations

from ..agents.governance import GovernanceLedger


def get_ledger() -> GovernanceLedger:
    return GovernanceLedger()
