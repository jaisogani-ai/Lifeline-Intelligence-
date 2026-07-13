"""Portfolio-level aggregations for the Banker Console Command Center strip."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from ..models import AgentRun, MSME, Transaction


def _latest_run_by_agent(db: Session, msme_id: int) -> dict[str, dict[str, Any]]:
    """Return the newest AgentRun.result per agent for a given MSME."""
    rows = (
        db.query(AgentRun)
        .filter(AgentRun.msme_id == msme_id)
        .order_by(AgentRun.started_at.desc())
        .all()
    )
    seen: dict[str, dict[str, Any]] = {}
    for r in rows:
        if r.agent in seen:
            continue
        seen[r.agent] = r.result or {}
    return seen


def portfolio_summary(db: Session) -> dict[str, Any]:
    """Aggregate the Command Center headline stats over the full portfolio."""
    msmes = db.query(MSME).all()
    financeable = 0.0
    fraud_blocked = 0.0
    rescued = 0
    ntc_onboarded = 0

    for m in msmes:
        latest = _latest_run_by_agent(db, m.id)
        buyers = latest.get("buyer_graph", {})
        fraud = latest.get("fraud_sentinel", {})
        rescue = latest.get("rescue", {})
        survival = latest.get("survival", {})
        evidence = latest.get("evidence", {})

        fraud_risk = fraud.get("fraud_risk", "LOW")
        if fraud_risk == "HIGH":
            # Annualise the 12-month bank credits — that's the exposure the bank
            # would have carried had they extended credit to this MSME.
            annual_credits = (
                db.query(Transaction)
                .filter(
                    Transaction.msme_id == m.id,
                    Transaction.direction == "credit",
                )
                .all()
            )
            fraud_blocked += sum(float(t.amount) for t in annual_credits)
            continue

        healthy = 0.0
        for b in buyers.get("buyers", []):
            if b.get("avg_delay_days", 0) < 90:
                healthy += float(b.get("receivables_outstanding", 0.0))
        financeable += healthy * 0.80

        runway = int(survival.get("cash_runway_days", 365))
        for rec in rescue.get("recommendations", []):
            projected = rec.get("projected_runway_after")
            if projected is None:
                continue
            if runway < 60 and projected >= 90:
                rescued += 1
                break

        if m.thin_file and int(evidence.get("evidence_integrity_score", 0)) >= 80:
            ntc_onboarded += 1

    return {
        "financeable_receivables_lakhs": round(financeable / 1e5, 2),
        "fraud_exposure_blocked_lakhs": round(fraud_blocked / 1e5, 2),
        "rescued_count": rescued,
        "ntc_onboarded_count": ntc_onboarded,
        "portfolio_size": len(msmes),
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _financeable(buyers: dict[str, Any], max_delay: int = 150) -> float:
    total = 0.0
    for b in buyers.get("buyers", []):
        if b.get("avg_delay_days", 0) < max_delay:
            total += float(b.get("receivables_outstanding", 0.0))
    return total * 0.80


def action_queue(db: Session) -> dict[str, Any]:
    """Rank every MSME by intervention priority — the RM's 'who do I call first'.

    Priority combines runway urgency, financeability, health gap, momentum and
    fraud status. Fraud-flagged MSMEs are surfaced as a separate risk lane so
    they do not crowd out revenue-generating rescue actions.
    """
    msmes = db.query(MSME).all()
    rows: list[dict[str, Any]] = []

    for m in msmes:
        latest = _latest_run_by_agent(db, m.id)
        survival = latest.get("survival", {})
        fraud = latest.get("fraud_sentinel", {})
        evidence = latest.get("evidence", {})
        buyers = latest.get("buyer_graph", {})
        rescue = latest.get("rescue", {})

        fraud_risk = fraud.get("fraud_risk", "LOW")
        runway = int(survival.get("cash_runway_days", 365))
        health = survival.get("overall_score")
        momentum = float(survival.get("features", {}).get("momentum", 0.0))
        confidence = int(survival.get("confidence", 0))
        financeable = _financeable(buyers)
        recs = rescue.get("recommendations", [])
        top = recs[0] if recs else {}
        eligible = float(top.get("eligible_amount", 0.0))

        if fraud_risk == "HIGH":
            rows.append(
                {
                    "msme_id": m.id,
                    "legal_name": m.legal_name,
                    "borrower_profile": survival.get("borrower_profile"),
                    "lane": "risk",
                    "priority_score": 100,
                    "why": "Fraud ring confirmed — freeze exposure & investigate",
                    "recommended_action": "Decline + Enhanced Due Diligence",
                    "revenue_opportunity_inr": 0.0,
                    "runway_days": runway,
                    "confidence": confidence,
                }
            )
            continue

        urgency = _clip((90 - runway) / 90.0)
        declining = _clip(-momentum)
        health_gap = _clip((100 - (health if health is not None else 55)) / 100.0)
        fin_norm = _clip(financeable / 5_000_000.0)
        raw = 0.45 * urgency + 0.25 * fin_norm + 0.15 * health_gap + 0.15 * declining
        score = int(round(100 * _clip(raw)))

        why = _build_why(m, runway, financeable, health, eligible, top)
        rows.append(
            {
                "msme_id": m.id,
                "legal_name": m.legal_name,
                "borrower_profile": survival.get("borrower_profile"),
                "lane": "grow",
                "priority_score": score,
                "why": why,
                "recommended_action": top.get("product", "Portfolio monitoring"),
                "revenue_opportunity_inr": round(eligible, 2),
                "runway_days": runway,
                "confidence": confidence,
            }
        )

    # Risk lane first (must-act), then grow lane by descending priority.
    rows.sort(key=lambda r: (0 if r["lane"] == "risk" else 1, -r["priority_score"]))
    for idx, r in enumerate(rows, start=1):
        r["rank"] = idx

    return {"queue": rows, "generated_at": datetime.utcnow().isoformat() + "Z"}


def _build_why(
    m: MSME,
    runway: int,
    financeable: float,
    health: int | None,
    eligible: float,
    top: dict[str, Any],
) -> str:
    if runway < 60 and financeable > 0:
        return f"{runway}d runway + ₹{financeable/1e5:.0f}L financeable receivables → discount now"
    if runway < 45:
        return f"{runway}d runway, thin receivables → pre-approved working-capital line"
    if m.thin_file:
        return "NTC borrower with clean evidence → onboard via CGTMSE/MUDRA"
    if health is not None and health >= 75:
        return f"Healthy (score {health}) → offer growth line ₹{eligible/1e5:.0f}L"
    return "Stable — routine monitoring"
