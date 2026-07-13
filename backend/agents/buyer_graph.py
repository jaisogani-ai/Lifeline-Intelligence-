"""BuyerGraphAgent — buyer-level receivables analytics and concentration warnings.

Coherence guarantees (PS3 data-quality requirement):
- ``total_receivables`` == sum of every buyer's outstanding (unpaid) amount.
- ``total_overdue`` == the subset of outstanding that is past its due date, using
  a clock-independent as-of date (the latest transaction date).
- Average payment delay is never shown negative; buyers who pay before the due
  date are flagged ``pays_early`` and rendered with an "Early" badge.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

import numpy as np

from ..models import Invoice, MSME, Transaction
from .base import BaseAgent

CONCENTRATION_THRESHOLD = 0.40


def _status_for_delay(days: int, pays_early: bool) -> str:
    if pays_early or days <= 30:
        return "green"
    if days <= 60:
        return "amber"
    return "red"


class BuyerGraphAgent(BaseAgent):
    """Aggregates receivables per buyer, computes delay trend and concentration."""

    name = "buyer_graph"

    def analyze(self, msme_id: int) -> dict[str, Any]:
        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")

        invoices = self.db.query(Invoice).filter(Invoice.msme_id == msme_id).all()
        if not invoices:
            return {
                "buyers": [],
                "concentration_warning": False,
                "total_receivables": 0.0,
                "total_overdue": 0.0,
            }

        as_of = self._as_of(msme_id, invoices)

        per_buyer: dict[str, list[Invoice]] = defaultdict(list)
        for inv in invoices:
            per_buyer[inv.buyer].append(inv)

        # Outstanding = unpaid invoices. This is the receivables book.
        outstanding_by_buyer: dict[str, float] = {}
        for buyer, group in per_buyer.items():
            outstanding_by_buyer[buyer] = sum(
                float(inv.amount) for inv in group if inv.paid_date is None
            )
        total_outstanding = sum(outstanding_by_buyer.values())
        denom = total_outstanding or 1.0

        buyers_out: list[dict[str, Any]] = []
        total_overdue = 0.0

        for buyer, group in per_buyer.items():
            paid_delays = [
                (inv.paid_date - inv.due_date).days for inv in group if inv.paid_date is not None
            ]
            mean_delay = float(np.mean(paid_delays)) if paid_delays else 0.0
            pays_early = mean_delay < -1
            avg_delay = max(0, int(round(mean_delay)))

            trend = self._delay_trend(group)

            outstanding = outstanding_by_buyer[buyer]
            overdue_here = sum(
                float(inv.amount)
                for inv in group
                if inv.paid_date is None and (as_of - inv.due_date).days > 0
            )
            total_overdue += overdue_here

            share = outstanding / denom
            risk_score = int(min(100, 40 * (avg_delay / 30) + 60 * share))
            buyers_out.append(
                {
                    "name": buyer,
                    "avg_delay_days": avg_delay,
                    "pays_early": pays_early,
                    "delay_trend": round(trend, 3),
                    "concentration": round(share, 3),
                    "receivables_outstanding": round(outstanding, 2),
                    "overdue_outstanding": round(overdue_here, 2),
                    "risk_score": risk_score,
                    "status": _status_for_delay(avg_delay, pays_early),
                }
            )

        buyers_out.sort(key=lambda b: (-b["risk_score"], -b["concentration"]))
        concentration_warning = (
            buyers_out[0]["concentration"] > CONCENTRATION_THRESHOLD if buyers_out else False
        )

        return {
            "buyers": buyers_out,
            "concentration_warning": concentration_warning,
            "total_receivables": round(total_outstanding, 2),
            "total_overdue": round(total_overdue, 2),
            "as_of": as_of.isoformat(),
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _as_of(self, msme_id: int, invoices: list[Invoice]) -> date:
        latest_txn = (
            self.db.query(Transaction.date)
            .filter(Transaction.msme_id == msme_id)
            .order_by(Transaction.date.desc())
            .first()
        )
        if latest_txn and latest_txn[0]:
            return latest_txn[0]
        return max((inv.due_date for inv in invoices), default=date(2026, 6, 30))

    def _delay_trend(self, group: list[Invoice]) -> float:
        recent = sorted(group, key=lambda inv: inv.issue_date)
        if len(recent) < 4:
            return 0.0
        first_half = recent[: len(recent) // 2]
        second_half = recent[len(recent) // 2 :]
        fh = [(inv.paid_date - inv.due_date).days for inv in first_half if inv.paid_date is not None]
        sh = [(inv.paid_date - inv.due_date).days for inv in second_half if inv.paid_date is not None]
        return (float(np.mean(sh or [0])) - float(np.mean(fh or [0]))) / max(
            float(np.mean(fh or [1])) or 1.0, 1.0
        )
