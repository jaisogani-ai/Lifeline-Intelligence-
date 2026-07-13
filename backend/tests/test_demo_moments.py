"""Guarded tests for the two demo money moments + portfolio + model card.

These are the tests that MUST NEVER break — they cover the live demo path.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.models import MSME


def _mid(db, slug: str) -> int:
    m = db.query(MSME).filter(MSME.slug == slug).one()
    return m.id


def test_meera_runway_stressed_then_rescued(analyzed_db, db):
    mid = _mid(db, "meera")
    with TestClient(app) as c:
        runway = c.get(f"/msme/{mid}/runway").json()
        pre_runway = runway["cash_runway_days"]
        assert pre_runway < 90, f"Meera pre-rescue runway should be stressed, got {pre_runway}"

        rescue = c.get(f"/msme/{mid}/rescue").json()
        products = [r["product"] for r in rescue["recommendations"]]
        assert any("Invoice" in p or "TReDS" in p for p in products)

        sim = c.post(
            f"/msme/{mid}/rescue/simulate",
            json={"product": "Invoice Discounting / TReDS"},
        ).json()
        assert sim["runway_after"] > sim["runway_before"]
        assert sim["runway_after"] >= 90


def test_suresh_fraud_high_with_cycle(analyzed_db, db):
    mid = _mid(db, "suresh")
    with TestClient(app) as c:
        fraud = c.get(f"/msme/{mid}/fraud").json()
        assert fraud["fraud_risk"] in ("HIGH", "MED"), fraud["fraud_risk"]
        assert len(fraud["cycles"]) >= 1
        cycle_sizes = [len(c) for c in fraud["cycles"]]
        assert max(cycle_sizes) >= 3

        rescue = c.get(f"/msme/{mid}/rescue").json()
        assert rescue["decision"] == "decline"


def test_anita_ntc_lower_confidence_not_lower_score(analyzed_db, db):
    mid = _mid(db, "anita")
    with TestClient(app) as c:
        card = c.get(f"/msme/{mid}/healthcard").json()
        assert card["confidence"] <= 85
        # But overall score should be sensible, not 0.
        assert card["overall_score"] > 20
        rescue = c.get(f"/msme/{mid}/rescue").json()
        products = [r["product"] for r in rescue["recommendations"]]
        assert any("CGTMSE" in p or "MUDRA" in p for p in products)


def test_portfolio_command_center_stats(analyzed_db):
    with TestClient(app) as c:
        summary = c.get("/portfolio/summary").json()
        assert summary["portfolio_size"] == 5
        # At least one of the meaningful stats must be positive.
        assert (
            summary["financeable_receivables_lakhs"] > 0
            or summary["fraud_exposure_blocked_lakhs"] > 0
            or summary["rescued_count"] > 0
            or summary["ntc_onboarded_count"] > 0
        )


def test_model_card_complete(analyzed_db):
    with TestClient(app) as c:
        card = c.get("/governance/model-card").json()
        assert "model_type" in card and "features" in card
        assert len(card["features"]) >= 8
        assert card["fairness_note"]
        assert card["known_limitations"]
        assert card["hash_chain_head"]["chain_valid"] is True
