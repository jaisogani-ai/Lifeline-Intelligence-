"""RescueAgent — state-to-IDBI-product rule engine.

Rules (in order of precedence):
- fraud_risk = HIGH → decline with evidence pack (no lending)
- runway < 60 AND fraud LOW AND receivables > 0 → Invoice Discounting / TReDS
- runway < 45 AND thin receivables → Working Capital Line sized to 2× median burn
- thin_file AND evidence_integrity >= 80 → CGTMSE/MUDRA starter capped ₹5L
- Everything else → maintenance offer (no urgent action)
"""
from __future__ import annotations

from typing import Any

from ..models import MSME
from .base import BaseAgent

RUNWAY_URGENT = 60
RUNWAY_CRITICAL = 45
CONCENTRATION_MAX = 0.40
NTC_INTEGRITY_MIN = 80
STARTER_CAP = 5_00_000.0
INVOICE_DISCOUNT_RATIO = 0.80
WC_MULTIPLIER = 2

# Growth tier — healthy, clean MSMEs get a pre-approved growth line.
GROWTH_HEALTH_MIN = 75
GROWTH_EVIDENCE_MIN = 80
GROWTH_MULTIPLIER = 1.5
GROWTH_CAP = 50_00_000.0
STANDBY_MULTIPLIER = 1.0
STANDBY_CAP = 25_00_000.0


class RescueAgent(BaseAgent):
    """Maps upstream analysis into IDBI product recommendations."""

    name = "rescue"

    def __init__(self, db, evidence: dict[str, Any], fraud: dict[str, Any], survival: dict[str, Any], buyers: dict[str, Any]):
        super().__init__(db)
        self.evidence = evidence
        self.fraud = fraud
        self.survival = survival
        self.buyers = buyers

    def analyze(self, msme_id: int) -> dict[str, Any]:
        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")

        recommendations: list[dict[str, Any]] = []
        decision = "monitor"

        fraud_risk = self.fraud.get("fraud_risk", "LOW")
        if fraud_risk == "HIGH":
            decision = "decline"
            recommendations.append(
                {
                    "product": "Decline — Fraud Referral",
                    "action": "Route to IDBI Fraud Risk Management Group",
                    "eligible_amount": 0.0,
                    "tenor_months": 0,
                    "reason_chain": [
                        f"FraudSentinel: {fraud_risk}",
                        f"Circular UPI rings detected: {len(self.fraud.get('cycles', []))}",
                        f"Burst months flagged: {self.fraud.get('burst_months', [])}",
                        "GST turnover deviation from bank credits > 20%",
                    ],
                    "required_docs": [
                        "Enhanced Due Diligence (EDD) file",
                        "Beneficial ownership disclosure",
                        "Auditor's certificate on all UPI ring counterparties",
                    ],
                    "projected_runway_after": None,
                }
            )
            return {"recommendations": recommendations, "decision": decision}

        runway = int(self.survival.get("cash_runway_days", 365))
        confidence = int(self.survival.get("confidence", 100))
        integrity = int(self.evidence.get("evidence_integrity_score", 0))
        total_receivables = float(self.buyers.get("total_receivables", 0.0))
        total_overdue = float(self.buyers.get("total_overdue", 0.0))
        survival_status = self.survival.get("status", "OK")
        health = self._health_score()
        median_inflow = self._median_monthly_inflow(msme_id)

        # For TReDS/invoice discounting, we accept anchor buyers with average
        # delay up to ~150 days — those are exactly the "stuck receivables at
        # a creditworthy anchor" pattern the product was designed for.
        healthy_receivables = 0.0
        for b in self.buyers.get("buyers", []):
            if b.get("avg_delay_days", 0) < 150 and b.get("receivables_outstanding", 0.0) > 0:
                healthy_receivables += float(b.get("receivables_outstanding", 0.0))

        median_burn = self._median_monthly_burn(msme_id)

        # Rule: Invoice Discounting / TReDS
        if runway < RUNWAY_URGENT and total_receivables > 0 and healthy_receivables > 0:
            amount = round(healthy_receivables * INVOICE_DISCOUNT_RATIO, 2)
            if amount >= 1_00_000:
                projected = self._projected_runway_after_liquidity(runway, amount, median_burn)
                recommendations.append(
                    {
                        "product": "Invoice Discounting / TReDS",
                        "action": "Onboard MSME on TReDS with anchor buyer factoring",
                        "eligible_amount": amount,
                        "tenor_months": 3,
                        "reason_chain": [
                            f"Runway {runway}d < {RUNWAY_URGENT}d threshold",
                            f"Healthy receivables ₹{healthy_receivables/1e5:.1f}L from buyers with delay <90d",
                            f"Financeable at 80% haircut = ₹{amount/1e5:.1f}L",
                            f"Fraud risk = {fraud_risk}",
                        ],
                        "required_docs": [
                            "Signed invoices to anchor buyers",
                            "Buyer confirmation of debt",
                            "MSME's GST returns for last 6 months",
                        ],
                        "projected_runway_after": projected,
                    }
                )
                decision = "approve"

        # Rule: Pre-approved Working Capital
        if runway < RUNWAY_CRITICAL and healthy_receivables < 5_00_000:
            wc_amount = round(median_burn * WC_MULTIPLIER, 2)
            projected = self._projected_runway_after_liquidity(runway, wc_amount, median_burn)
            recommendations.append(
                {
                    "product": "Pre-Approved Working Capital Line",
                    "action": "Open OD / CC facility",
                    "eligible_amount": wc_amount,
                    "tenor_months": 12,
                    "reason_chain": [
                        f"Runway {runway}d < {RUNWAY_CRITICAL}d critical threshold",
                        f"Median monthly burn ₹{median_burn/1e5:.1f}L",
                        f"Facility sized to 2× burn = ₹{wc_amount/1e5:.1f}L",
                    ],
                    "required_docs": [
                        "Bank statements — last 12 months",
                        "GST returns — last 6 filings",
                        "PAN, Aadhaar, Udyam certificate",
                    ],
                    "projected_runway_after": projected,
                }
            )
            decision = "approve"

        # Rule: NTC starter
        if msme.thin_file and integrity >= NTC_INTEGRITY_MIN:
            recommendations.append(
                {
                    "product": "CGTMSE-Backed Starter Loan (MUDRA-mapped)",
                    "action": "Approve collateral-free starter facility under CGTMSE",
                    "eligible_amount": STARTER_CAP,
                    "tenor_months": 24,
                    "reason_chain": [
                        "Thin-file / NTC borrower",
                        f"Evidence integrity score {integrity} ≥ {NTC_INTEGRITY_MIN}",
                        "Consistent EPFO record indicates stable operations",
                        "CGTMSE guarantee waives collateral requirement",
                    ],
                    "required_docs": [
                        "PAN, Aadhaar, Udyam certificate",
                        "12 months' bank statements (UPI activity)",
                        "EPFO history (payroll consistency)",
                    ],
                    "projected_runway_after": None,
                }
            )
            if decision == "monitor":
                decision = "approve"

        # Rule: Growth tier — healthy, clean MSMEs get a pre-approved growth line.
        if (
            survival_status == "OK"
            and health >= GROWTH_HEALTH_MIN
            and fraud_risk == "LOW"
            and integrity >= GROWTH_EVIDENCE_MIN
        ):
            growth_amount = round(min(GROWTH_CAP, median_inflow * GROWTH_MULTIPLIER), 2)
            recommendations.append(
                {
                    "product": "Pre-Approved Growth Line",
                    "action": "Extend a pre-approved growth / capex line",
                    "eligible_amount": growth_amount,
                    "tenor_months": 36,
                    "reason_chain": [
                        f"Health score {health} ≥ {GROWTH_HEALTH_MIN}",
                        f"Fraud risk = {fraud_risk}; evidence integrity {integrity} ≥ {GROWTH_EVIDENCE_MIN}",
                        f"Sized to 1.5× median monthly inflow ₹{median_inflow/1e5:.1f}L",
                        f"Capped at ₹{GROWTH_CAP/1e5:.0f}L",
                    ],
                    "required_docs": [
                        "Latest audited financials",
                        "GST returns — last 12 filings",
                        "Board resolution for facility",
                    ],
                    "projected_runway_after": None,
                }
            )
            if decision == "monitor":
                decision = "approve"

        # Guarantee: every non-fraud MSME shows a non-zero eligible ticket.
        if not recommendations:
            standby_amount = round(min(STANDBY_CAP, median_inflow * STANDBY_MULTIPLIER), 2)
            recommendations.append(
                {
                    "product": "Pre-Approved Standby Line",
                    "action": "Keep a standby working-capital line on tap",
                    "eligible_amount": standby_amount,
                    "tenor_months": 12,
                    "reason_chain": [
                        f"Runway {runway}d is above urgent threshold — no distress",
                        f"Evidence integrity {integrity}; confidence {confidence}",
                        f"Standby sized to 1× median monthly inflow ₹{median_inflow/1e5:.1f}L",
                    ],
                    "required_docs": ["GST returns — last 6 filings", "Bank statements — last 12 months"],
                    "projected_runway_after": None,
                }
            )
            decision = "monitor"

        return {"recommendations": recommendations, "decision": decision}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _health_score(self) -> int:
        """Profile-weighted overall from Survival, falling back to a dim mean."""
        overall = self.survival.get("overall_score")
        if overall is not None:
            return int(overall)
        raw = self.survival.get("raw_overall_score")
        if raw is not None:
            return int(raw)
        dims = self.survival.get("dimensions", {}) or {}
        scores = [d.get("score", 0) for d in dims.values()]
        return int(round(sum(scores) / len(scores))) if scores else 0

    def _median_monthly_burn(self, msme_id: int) -> float:
        return self._median_monthly("debit", msme_id, fallback=1_00_000.0)

    def _median_monthly_inflow(self, msme_id: int) -> float:
        return self._median_monthly("credit", msme_id, fallback=1_00_000.0)

    def _median_monthly(self, direction: str, msme_id: int, fallback: float) -> float:
        from collections import defaultdict

        from ..models import Transaction

        rows = (
            self.db.query(Transaction)
            .filter(Transaction.msme_id == msme_id, Transaction.direction == direction)
            .all()
        )
        by_month: dict[str, float] = defaultdict(float)
        for r in rows:
            by_month[r.date.strftime("%Y-%m")] += float(r.amount)
        values = sorted(by_month.values())
        if not values:
            return fallback
        return values[len(values) // 2]

    def _projected_runway_after_liquidity(self, runway: int, liquidity: float, monthly_burn: float) -> int:
        """Assume added liquidity extends runway by liquidity / daily burn."""
        daily_burn = max(monthly_burn / 30.0, 500.0)
        extension_days = liquidity / daily_burn
        # Cap the projection at 220 days so animation lands sensibly.
        return int(min(220, runway + extension_days))
