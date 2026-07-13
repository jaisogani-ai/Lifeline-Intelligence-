"""REST endpoints exposed by the LIFELINE backend."""
from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from ..agents.governance import GovernanceLedger
from ..agents.orchestrator import Orchestrator
from ..models import AgentRun, MSME, get_db
from .dependencies import get_ledger
from .model_card import build_model_card, build_model_card_markdown
from .portfolio import action_queue, portfolio_summary


router = APIRouter()


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _latest_agent_result(db: Session, msme_id: int, agent: str) -> dict[str, Any] | None:
    row = (
        db.query(AgentRun)
        .filter(AgentRun.msme_id == msme_id, AgentRun.agent == agent)
        .order_by(AgentRun.started_at.desc())
        .first()
    )
    return row.result if row else None


def _load_latest_bundle(db: Session, msme_id: int) -> dict[str, dict[str, Any]]:
    return {
        "evidence": _latest_agent_result(db, msme_id, "evidence") or {},
        "fraud": _latest_agent_result(db, msme_id, "fraud_sentinel") or {},
        "survival": _latest_agent_result(db, msme_id, "survival") or {},
        "buyers": _latest_agent_result(db, msme_id, "buyer_graph") or {},
        "rescue": _latest_agent_result(db, msme_id, "rescue") or {},
        "explanation": _latest_agent_result(db, msme_id, "explainer") or {},
    }


def _overall_score(survival: dict[str, Any]) -> tuple[int | None, str]:
    """Return (score, status). Score is None when integrity-gated (WITHHELD)."""
    if survival.get("status") == "WITHHELD":
        return None, "withheld"
    overall = survival.get("overall_score")
    if overall is None:
        dims = survival.get("dimensions", {}) or {}
        if not dims:
            return 0, "red"
        scores = [d.get("score", 0) for d in dims.values()]
        overall = int(round(sum(scores) / max(len(scores), 1)))
    if overall >= 70:
        status = "green"
    elif overall >= 40:
        status = "amber"
    else:
        status = "red"
    return int(overall), status


def _msme_brief(m: MSME) -> dict[str, Any]:
    return {
        "id": m.id,
        "slug": m.slug,
        "legal_name": m.legal_name,
        "sector": m.sector,
        "location": m.location,
        "thin_file": bool(m.thin_file),
        "persona_tag": m.persona_tag,
    }


# ------------------------------------------------------------------
# MSME listing
# ------------------------------------------------------------------


@router.get("/msme/list")
def list_msmes(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Return the portfolio table row per MSME."""
    msmes = db.query(MSME).order_by(MSME.id.asc()).all()
    out: list[dict[str, Any]] = []
    for m in msmes:
        bundle = _load_latest_bundle(db, m.id)
        survival = bundle["survival"]
        fraud = bundle["fraud"]
        evidence = bundle["evidence"]
        overall, status = _overall_score(survival)
        out.append(
            {
                **_msme_brief(m),
                "overall_score": overall,
                "overall_status": status,
                "integrity_withheld": survival.get("status") == "WITHHELD",
                "borrower_profile": survival.get("borrower_profile"),
                "cash_runway_days": int(survival.get("cash_runway_days", 0)),
                "confidence": int(survival.get("confidence", 0)),
                "fraud_risk": fraud.get("fraud_risk", "UNKNOWN"),
                "evidence_integrity_score": int(evidence.get("evidence_integrity_score", 0)),
                "has_analysis": bool(survival),
            }
        )
    return out


# ------------------------------------------------------------------
# Analyze pipeline
# ------------------------------------------------------------------


@router.post("/msme/{msme_id}/analyze")
def analyze(msme_id: int, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    msme = db.get(MSME, msme_id)
    if not msme:
        raise HTTPException(status_code=404, detail="MSME not found")
    orchestrator = Orchestrator(db)
    t0 = time.perf_counter()
    result = orchestrator.run(msme_id)
    duration_ms = int((time.perf_counter() - t0) * 1000)
    response.headers["X-Analyze-Duration-Ms"] = str(duration_ms)
    result["msme"] = _msme_brief(msme)
    result["duration_ms"] = duration_ms
    return result


# ------------------------------------------------------------------
# Per-MSME reads
# ------------------------------------------------------------------


@router.get("/msme/{msme_id}/healthcard")
def get_healthcard(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    m = db.get(MSME, msme_id)
    if not m:
        raise HTTPException(status_code=404, detail="MSME not found")
    bundle = _load_latest_bundle(db, msme_id)
    survival = bundle["survival"]
    fraud = bundle["fraud"]
    evidence = bundle["evidence"]
    overall, status = _overall_score(survival)
    return {
        "msme": _msme_brief(m),
        "overall_score": overall,
        "overall_status": status,
        "integrity_withheld": survival.get("status") == "WITHHELD",
        "withheld_reason": survival.get("withheld_reason"),
        "borrower_profile": survival.get("borrower_profile"),
        "profile_label": survival.get("profile_label"),
        "cash_runway_days": int(survival.get("cash_runway_days", 0)),
        "confidence": int(survival.get("confidence", 0)),
        "dimensions": survival.get("dimensions", {}),
        "top_drivers": survival.get("top_drivers", []),
        "evidence_integrity_score": int(evidence.get("evidence_integrity_score", 0)),
        "fraud_risk": fraud.get("fraud_risk", "UNKNOWN"),
        "daily_balance_projection": survival.get("daily_balance_projection", []),
    }


@router.get("/msme/{msme_id}/fraud")
def get_fraud(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    return _latest_agent_result(db, msme_id, "fraud_sentinel") or {}


@router.get("/msme/{msme_id}/buyers")
def get_buyers(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    return _latest_agent_result(db, msme_id, "buyer_graph") or {}


@router.get("/msme/{msme_id}/runway")
def get_runway(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    survival = _latest_agent_result(db, msme_id, "survival") or {}
    return {
        "cash_runway_days": int(survival.get("cash_runway_days", 0)),
        "daily_balance_projection": survival.get("daily_balance_projection", []),
        "confidence": int(survival.get("confidence", 0)),
    }


@router.get("/msme/{msme_id}/rescue")
def get_rescue(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    return _latest_agent_result(db, msme_id, "rescue") or {"recommendations": [], "decision": "unanalyzed"}


@router.get("/msme/{msme_id}/explanation")
def get_explanation(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    return _latest_agent_result(db, msme_id, "explainer") or {}


@router.get("/msme/{msme_id}/transcript")
def get_transcript(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Agent debate trail — how the 8 agents reached this decision."""
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    transcript = _latest_agent_result(db, msme_id, "transcript") or {"entries": []}
    return {"msme_id": msme_id, **transcript}


@router.post("/msme/{msme_id}/whatif")
def whatif(msme_id: int, body: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, Any]:
    """Server-side Grow-Path recompute: re-score with chosen actions applied."""
    from ..agents.survival import SurvivalAgent

    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    actions = body.get("actions") or []
    boost = body.get("boost", 0)
    if not isinstance(actions, list):
        raise HTTPException(status_code=400, detail="actions must be a list")
    evidence = _latest_agent_result(db, msme_id, "evidence") or {}
    fraud = _latest_agent_result(db, msme_id, "fraud_sentinel") or {}
    agent = SurvivalAgent(db, evidence=evidence, fraud=fraud)
    return agent.whatif(msme_id, [str(a) for a in actions], float(boost or 0))


@router.get("/msme/{msme_id}/pipeline")
def get_pipeline(msme_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    rows = (
        db.query(AgentRun)
        .filter(AgentRun.msme_id == msme_id, AgentRun.agent != "transcript")
        .order_by(AgentRun.started_at.asc())
        .all()
    )
    steps = [
        {
            "agent": r.agent,
            "status": r.status,
            "duration_ms": r.duration_ms,
            "started_at": r.started_at.isoformat() + "Z" if r.started_at else None,
        }
        for r in rows
    ]
    return {
        "msme_id": msme_id,
        "steps": steps,
        "total_duration_ms": sum(s["duration_ms"] for s in steps),
    }


# ------------------------------------------------------------------
# Rescue simulation
# ------------------------------------------------------------------


@router.post("/msme/{msme_id}/rescue/simulate")
def simulate_rescue(msme_id: int, body: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MSME, msme_id):
        raise HTTPException(status_code=404, detail="MSME not found")
    survival = _latest_agent_result(db, msme_id, "survival") or {}
    rescue = _latest_agent_result(db, msme_id, "rescue") or {}
    runway_before = int(survival.get("cash_runway_days", 0))
    product = body.get("product") or ""
    amount_override = body.get("amount")

    match = None
    for rec in rescue.get("recommendations", []):
        if rec.get("product", "").lower() == product.lower():
            match = rec
            break
    if match is None and rescue.get("recommendations"):
        match = rescue["recommendations"][0]

    if match is None:
        raise HTTPException(status_code=400, detail="No recommendation available to simulate")

    amount = float(amount_override) if amount_override is not None else float(match.get("eligible_amount", 0.0))
    projected = match.get("projected_runway_after")
    if projected is None:
        # Fallback: extend by amount / daily burn (approximate)
        daily_burn = max((survival.get("features", {}).get("inflow_mean", 5_00_000) or 5_00_000) / 30 * 0.7, 500)
        projected = int(min(220, runway_before + amount / daily_burn))
    return {
        "product": match["product"],
        "amount_applied": amount,
        "runway_before": runway_before,
        "runway_after": int(projected),
    }


# ------------------------------------------------------------------
# Portfolio + Governance
# ------------------------------------------------------------------


@router.get("/portfolio/summary")
def get_portfolio_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    return portfolio_summary(db)


@router.get("/portfolio/action-queue")
def get_action_queue(db: Session = Depends(get_db)) -> dict[str, Any]:
    """RM to-do list: MSMEs ranked by intervention priority."""
    return action_queue(db)


@router.get("/governance/model-card")
def get_model_card() -> dict[str, Any]:
    return build_model_card()


@router.get("/governance/model-card.md", response_class=PlainTextResponse)
def get_model_card_markdown() -> Response:
    md = build_model_card_markdown()
    return PlainTextResponse(
        md,
        headers={"Content-Disposition": 'attachment; filename="lifeline-model-card.md"'},
    )


# ------------------------------------------------------------------
# Audit chain
# ------------------------------------------------------------------


@router.get("/audit/verify")
def verify_chain(ledger: GovernanceLedger = Depends(get_ledger)) -> dict[str, Any]:
    return ledger.verify()


@router.get("/audit/{msme_id}")
def get_audit_blocks(msme_id: int, ledger: GovernanceLedger = Depends(get_ledger)) -> list[dict[str, Any]]:
    return list(ledger.iter_blocks(msme_id=msme_id))
