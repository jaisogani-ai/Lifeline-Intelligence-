"""Base agent contract shared by every LIFELINE agent."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from ..models import AgentRun


class BaseAgent(ABC):
    """Abstract base class for LIFELINE agents.

    Each agent runs against a single MSME and returns a JSON-serializable dict.
    The base class handles timing and persistence to the ``agent_runs`` table.
    """

    name: str = "base"

    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def analyze(self, msme_id: int) -> dict[str, Any]:
        """Do the work. Subclasses implement this; ``run`` wraps it."""

    def run(self, msme_id: int) -> dict[str, Any]:
        """Execute :meth:`analyze` and persist the outcome."""
        started_at = datetime.utcnow()
        t0 = time.perf_counter()
        status = "ok"
        try:
            result = self.analyze(msme_id)
        except Exception as exc:
            status = "error"
            result = {"error": str(exc), "type": type(exc).__name__}
            raise
        finally:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            run = AgentRun(
                msme_id=msme_id,
                agent=self.name,
                status=status,
                duration_ms=duration_ms,
                started_at=started_at,
                result=result if status == "ok" else {"error": result.get("error")},
            )
            self.db.add(run)
            self.db.commit()
        return result
