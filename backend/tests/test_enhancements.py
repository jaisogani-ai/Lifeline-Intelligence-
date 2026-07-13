"""Guard tests for the Part-A / Part-B enhancements.

These lock in the critical fixes: integrity gating, receivables coherence,
MSMED S.16 compound interest, the RM action queue ordering, and the growth tier.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.api.finance import interest_43bh
from backend.main import app
from backend.models import MSME


def _mid(db, slug: str) -> int:
    return db.query(MSME).filter(MSME.slug == slug).one().id


# ------------------------------------------------------------------
# A1 — 43B(h) compound interest, monthly rests, 3× bank rate
# ------------------------------------------------------------------


def test_43bh_compound_monthly_known_values():
    # ₹10L, 105 days overdue → 60 effective days = exactly 2 monthly rests.
    # 10,00,000 × ((1 + 0.18/12)^2 − 1) = 10,00,000 × 0.030225 = ₹30,225.00
    assert interest_43bh(1_000_000, 105) == pytest.approx(30_225.00, abs=0.01)
    # Half a month (15 effective days) at 1.5% monthly, compounded.
    assert interest_43bh(500_000, 60) == pytest.approx(3_736.04, abs=0.05)


def test_43bh_zero_before_appointed_day():
    # Nothing accrues until the 45-day appointed-day limit is crossed.
    assert interest_43bh(500_000, 30) == 0.0
    assert interest_43bh(500_000, 45) == 0.0


def test_43bh_is_compound_not_simple():
    # Compound must exceed the naive simple-interest figure for the same period.
    principal, days = 1_000_000, 105
    effective_years = (days - 45) / 365
    simple = principal * 0.18 * effective_years
    assert interest_43bh(principal, days) > simple


# ------------------------------------------------------------------
# A2 — integrity gating (fraud-credit interlock)
# ------------------------------------------------------------------


def test_suresh_score_withheld(analyzed_db, db):
    mid = _mid(db, "suresh")
    with TestClient(app) as c:
        card = c.get(f"/msme/{mid}/healthcard").json()
        assert card["integrity_withheld"] is True
        assert card["overall_score"] is None
        assert card["overall_status"] == "withheld"
        assert card["confidence"] <= 40
        assert card["withheld_reason"]


def test_fraud_msme_not_healthier_than_honest_stressed(analyzed_db, db):
    """A fraud-flagged MSME must never render a numeric score at all."""
    suresh = _mid(db, "suresh")
    meera = _mid(db, "meera")
    with TestClient(app) as c:
        rows = {r["slug"]: r for r in c.get("/msme/list").json()}
        assert rows["suresh"]["overall_score"] is None
        assert rows["suresh"]["integrity_withheld"] is True
        # Meera (honest, stressed) still publishes a real score.
        assert isinstance(rows["meera"]["overall_score"], int)


# ------------------------------------------------------------------
# A3 — Rajesh receivables coherence
# ------------------------------------------------------------------


def test_rajesh_receivables_coherent(analyzed_db, db):
    mid = _mid(db, "rajesh")
    with TestClient(app) as c:
        buyers = c.get(f"/msme/{mid}/buyers").json()
        total = buyers["total_receivables"]
        summed = sum(b["receivables_outstanding"] for b in buyers["buyers"])
        assert total == pytest.approx(summed, abs=1.0)
        # No negative average delay is ever surfaced.
        for b in buyers["buyers"]:
            assert b["avg_delay_days"] >= 0
        # Overdue is a subset of total outstanding.
        assert buyers["total_overdue"] <= total + 1


def test_rajesh_receivables_stress_reasonable(analyzed_db, db):
    mid = _mid(db, "rajesh")
    with TestClient(app) as c:
        card = c.get(f"/msme/{mid}/healthcard").json()
        # A strong manufacturer with a small overdue slice scores well on receivables.
        assert card["dimensions"]["receivables_stress"]["score"] >= 70


# ------------------------------------------------------------------
# A4 — trajectory scoring maps sign to colour
# ------------------------------------------------------------------


def test_trajectory_status_matches_sign(analyzed_db, db):
    with TestClient(app) as c:
        # Declining personas → red trajectory.
        for slug in ("meera", "vikram"):
            card = c.get(f"/msme/{_mid(db, slug)}/healthcard").json()
            traj = card["dimensions"]["trajectory"]
            assert traj["status"] == "red"
            assert traj["score"] < 40


# ------------------------------------------------------------------
# A5 — growth tier gives healthy MSMEs a non-zero ticket
# ------------------------------------------------------------------


def test_growth_tier_rajesh_nonzero_ticket(analyzed_db, db):
    mid = _mid(db, "rajesh")
    with TestClient(app) as c:
        rescue = c.get(f"/msme/{mid}/rescue").json()
        growth = [r for r in rescue["recommendations"] if "Growth" in r["product"]]
        assert growth, "Rajesh should be offered a Pre-Approved Growth Line"
        assert growth[0]["eligible_amount"] > 0


def test_every_non_fraud_msme_has_nonzero_ticket(analyzed_db, db):
    with TestClient(app) as c:
        for slug in ("rajesh", "meera", "anita", "vikram"):
            rescue = c.get(f"/msme/{_mid(db, slug)}/rescue").json()
            max_ticket = max((r["eligible_amount"] for r in rescue["recommendations"]), default=0)
            assert max_ticket > 0, f"{slug} should have a non-zero eligible ticket"


# ------------------------------------------------------------------
# B6 — RM action queue ordering
# ------------------------------------------------------------------


def test_action_queue_orders_meera_or_vikram_first(analyzed_db, db):
    with TestClient(app) as c:
        queue = c.get("/portfolio/action-queue").json()["queue"]
        assert queue, "queue should not be empty"
        # Every entry is ranked and carries a reason + action.
        assert queue[0]["rank"] == 1
        for e in queue:
            assert e["why"] and e["recommended_action"]
        # The first actionable (lending) item is the most urgent stressed MSME.
        grow = [e for e in queue if e["lane"] == "grow"]
        assert grow[0]["legal_name"] in ("Meera Garments LLP", "Vikram Electronics")


def test_action_queue_flags_fraud_separately(analyzed_db, db):
    with TestClient(app) as c:
        queue = c.get("/portfolio/action-queue").json()["queue"]
        suresh = [e for e in queue if e["legal_name"] == "Suresh Global Traders"][0]
        assert suresh["lane"] == "risk"
        assert suresh["revenue_opportunity_inr"] == 0


# ------------------------------------------------------------------
# B7 — loan-type aware analysis
# ------------------------------------------------------------------


def test_borrower_profile_on_card(analyzed_db, db):
    with TestClient(app) as c:
        rajesh = c.get(f"/msme/{_mid(db, 'rajesh')}/healthcard").json()
        assert rajesh["borrower_profile"] == "manufacturer"
        assert "receivables" in rajesh["profile_label"].lower()
        anita = c.get(f"/msme/{_mid(db, 'anita')}/healthcard").json()
        assert anita["borrower_profile"] == "kirana"


# ------------------------------------------------------------------
# B8 — agent debate transcript
# ------------------------------------------------------------------


def test_transcript_has_all_agents(analyzed_db, db):
    with TestClient(app) as c:
        t = c.get(f"/msme/{_mid(db, 'suresh')}/transcript").json()
        agents = [e["agent"] for e in t["entries"]]
        for expected in ("evidence", "fraud_sentinel", "survival", "rescue"):
            assert expected in agents
        # Suresh's survival verdict must reflect the withheld score.
        survival_entry = [e for e in t["entries"] if e["agent"] == "survival"][0]
        assert "withheld" in survival_entry["verdict"].lower()


# ------------------------------------------------------------------
# B9 — server-side what-if recompute
# ------------------------------------------------------------------


def test_whatif_recomputes_runway_and_score(analyzed_db, db):
    mid = _mid(db, "meera")
    with TestClient(app) as c:
        base = c.get(f"/msme/{mid}/runway").json()["cash_runway_days"]
        out = c.post(f"/msme/{mid}/whatif", json={"actions": ["buyers", "gst"], "boost": 10}).json()
        assert out["runway_before"] == base
        assert out["cash_runway_days"] > base
        assert 0 <= out["overall_score"] <= 100
        assert out["eligible_ticket_inr"] >= 0


# ------------------------------------------------------------------
# B10 — fraud graph layout hints
# ------------------------------------------------------------------


def test_fraud_graph_has_layout_hints(analyzed_db, db):
    with TestClient(app) as c:
        graph = c.get(f"/msme/{_mid(db, 'suresh')}/fraud").json()["graph"]
        ring_nodes = [n for n in graph["nodes"] if n.get("ring") == "fraud"]
        assert ring_nodes, "fraud-ring nodes should carry ring layout hints"
        assert all("fx" in n and "fy" in n for n in ring_nodes)
        # Edges carry timestamps for tooltips.
        assert any(l.get("first_ts") and l.get("last_ts") for l in graph["links"])
