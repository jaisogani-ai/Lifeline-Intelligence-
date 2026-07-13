"""EvidenceAgent — deterministic checks on GST/PAN/Udyam consistency and filings."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from rapidfuzz import fuzz, utils as fuzz_utils
from sqlalchemy import func

from ..models import GSTFiling, MSME, Transaction
from .base import BaseAgent

NAME_MATCH_THRESHOLD = 85
GST_DEVIATION_THRESHOLD = 0.20


class EvidenceAgent(BaseAgent):
    """Computes an evidence-integrity score and lists concrete findings."""

    name = "evidence"

    def analyze(self, msme_id: int) -> dict[str, Any]:
        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")

        score = 100
        findings: list[dict[str, str]] = []

        # 1. Entity-name consistency across PAN/GST/Udyam using rapidfuzz.
        name_pairs = [
            ("PAN vs GST", msme.pan_name, msme.gst_name),
            ("PAN vs Udyam", msme.pan_name, msme.udyam_name),
            ("GST vs Udyam", msme.gst_name, msme.udyam_name),
        ]
        min_similarity = 100
        for label, a, b in name_pairs:
            similarity = int(
                fuzz.token_sort_ratio(a, b, processor=fuzz_utils.default_process)
            )
            min_similarity = min(min_similarity, similarity)
            if similarity < NAME_MATCH_THRESHOLD:
                findings.append(
                    {
                        "severity": "high",
                        "code": "NAME_MISMATCH",
                        "message": f"{label} similarity only {similarity}%: '{a}' vs '{b}'",
                    }
                )
                score -= 15

        # 2. GST turnover vs bank credits — only applies to GST-registered MSMEs.
        if msme.gstin:
            credits_by_quarter = self._credits_by_quarter(msme_id)
            declared_by_quarter = self._declared_by_quarter(msme_id)
            for q, credits in credits_by_quarter.items():
                declared = declared_by_quarter.get(q, 0.0)
                if credits <= 0:
                    continue
                deviation = abs(credits - declared) / max(credits, 1.0)
                if deviation > GST_DEVIATION_THRESHOLD:
                    pct = int(deviation * 100)
                    findings.append(
                        {
                            "severity": "high",
                            "code": "GST_TURNOVER_DEVIATION",
                            "message": (
                                f"{q}: GST declared ₹{declared/1e5:.1f}L vs bank credits "
                                f"₹{credits/1e5:.1f}L ({pct}% deviation)"
                            ),
                        }
                    )
                    score -= 10

        # 3. GST filing punctuality.
        late_count, total_filings = self._filing_punctuality(msme_id)
        if total_filings:
            if late_count > 0:
                findings.append(
                    {
                        "severity": "medium" if late_count <= 2 else "high",
                        "code": "GST_FILING_DELAY",
                        "message": f"{late_count} of {total_filings} GST filings were late",
                    }
                )
                score -= min(15, 3 * late_count)
        else:
            findings.append(
                {
                    "severity": "info",
                    "code": "NO_GST_FILINGS",
                    "message": "No GST filings on record (below threshold / unregistered)",
                }
            )

        score = max(0, min(100, score))
        return {
            "evidence_integrity_score": score,
            "name_similarity_min": min_similarity,
            "findings": findings,
        }

    # ------------------------------------------------------------------
    # Internal aggregations
    # ------------------------------------------------------------------

    def _credits_by_quarter(self, msme_id: int) -> dict[str, float]:
        rows = (
            self.db.query(Transaction)
            .filter(Transaction.msme_id == msme_id, Transaction.direction == "credit")
            .all()
        )
        out: dict[str, float] = {}
        for r in rows:
            q = f"{r.date.year}-Q{((r.date.month - 1) // 3) + 1}"
            out[q] = out.get(q, 0.0) + float(r.amount)
        return out

    def _declared_by_quarter(self, msme_id: int) -> dict[str, float]:
        rows = self.db.query(GSTFiling).filter(GSTFiling.msme_id == msme_id).all()
        out: dict[str, float] = {}
        for r in rows:
            year, month = r.period.split("-")
            q = f"{year}-Q{((int(month) - 1) // 3) + 1}"
            out[q] = out.get(q, 0.0) + float(r.turnover_declared)
        return out

    def _filing_punctuality(self, msme_id: int) -> tuple[int, int]:
        rows = self.db.query(GSTFiling).filter(GSTFiling.msme_id == msme_id).all()
        late = 0
        for r in rows:
            if r.filing_date and r.due_date and r.filing_date > r.due_date + timedelta(days=2):
                late += 1
        return late, len(rows)
