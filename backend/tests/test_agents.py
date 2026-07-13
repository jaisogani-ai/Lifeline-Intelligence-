"""Unit tests for each LIFELINE agent against the seeded personas."""
from __future__ import annotations

import pytest

from backend.agents.buyer_graph import BuyerGraphAgent
from backend.agents.evidence import EvidenceAgent
from backend.agents.fraud_sentinel import FraudSentinelAgent
from backend.agents.survival import SurvivalAgent
from backend.models import MSME


def _msme(db, slug: str) -> MSME:
    m = db.query(MSME).filter(MSME.slug == slug).one_or_none()
    assert m is not None, f"seed missing MSME slug={slug}"
    return m


def test_evidence_flags_suresh_name_mismatch(db):
    m = _msme(db, "suresh")
    result = EvidenceAgent(db).run(m.id)
    findings = result["findings"]
    codes = [f["code"] for f in findings]
    assert "NAME_MISMATCH" in codes
    assert result["evidence_integrity_score"] < 80


def test_evidence_rajesh_is_clean(db):
    m = _msme(db, "rajesh")
    result = EvidenceAgent(db).run(m.id)
    assert result["evidence_integrity_score"] >= 70


def test_fraud_sentinel_detects_suresh_cycle(db):
    m = _msme(db, "suresh")
    result = FraudSentinelAgent(db).run(m.id)
    assert result["fraud_risk"] in ("HIGH", "MED")
    assert len(result["cycles"]) >= 1


def test_fraud_sentinel_rajesh_low(db):
    m = _msme(db, "rajesh")
    result = FraudSentinelAgent(db).run(m.id)
    assert result["fraud_risk"] == "LOW"
    assert result["cycles"] == []


def test_survival_meera_runway_stressed(db):
    m = _msme(db, "meera")
    result = SurvivalAgent(db).run(m.id)
    assert result["cash_runway_days"] < 90


def test_survival_anita_thin_data_valid_card(db):
    m = _msme(db, "anita")
    result = SurvivalAgent(db).run(m.id)
    assert 0 <= result["cash_runway_days"] <= 365
    assert result["confidence"] < 90
    dims = result["dimensions"]
    assert set(dims.keys()) == {
        "cashflow_vitality",
        "receivables_stress",
        "gst_discipline",
        "payroll_stability",
        "trajectory",
        "stress_probability",
    }


def test_buyer_graph_meera_concentration_warning(db):
    m = _msme(db, "meera")
    result = BuyerGraphAgent(db).run(m.id)
    assert result["concentration_warning"] is True
    assert len(result["buyers"]) >= 3
    assert result["buyers"][0]["concentration"] > 0.20
