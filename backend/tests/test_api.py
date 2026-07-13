"""End-to-end API smoke tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def client(analyzed_db=None):
    with TestClient(app) as c:
        yield c


def _ensure_analyzed(client):
    # The analyzed_db fixture may not have run before this module; kick a fresh
    # analyze so /msme/list has data.
    listing = client.get("/msme/list").json()
    for row in listing:
        if not row.get("has_analysis"):
            client.post(f"/msme/{row['id']}/analyze")


def test_list_endpoint_returns_five_msmes(analyzed_db):
    with TestClient(app) as c:
        r = c.get("/msme/list")
        assert r.status_code == 200
        assert len(r.json()) == 5


def test_all_endpoints_all_personas(analyzed_db):
    with TestClient(app) as c:
        listing = c.get("/msme/list").json()
        assert len(listing) == 5
        for row in listing:
            mid = row["id"]
            for path in (
                f"/msme/{mid}/healthcard",
                f"/msme/{mid}/fraud",
                f"/msme/{mid}/buyers",
                f"/msme/{mid}/runway",
                f"/msme/{mid}/rescue",
                f"/msme/{mid}/explanation",
                f"/msme/{mid}/pipeline",
            ):
                r = c.get(path)
                assert r.status_code == 200, f"{path} failed with {r.status_code}"
                assert r.json() is not None


def test_portfolio_summary(analyzed_db):
    with TestClient(app) as c:
        r = c.get("/portfolio/summary")
        assert r.status_code == 200
        body = r.json()
        assert body["portfolio_size"] == 5
        assert body["financeable_receivables_lakhs"] >= 0
        assert body["fraud_exposure_blocked_lakhs"] >= 0


def test_model_card(analyzed_db):
    with TestClient(app) as c:
        r = c.get("/governance/model-card")
        assert r.status_code == 200
        card = r.json()
        assert card["model_type"].startswith("LightGBM")
        assert "shap_global_importance" in card
        assert card["hash_chain_head"]["chain_valid"] is True


def test_model_card_markdown_downloads(analyzed_db):
    with TestClient(app) as c:
        r = c.get("/governance/model-card.md")
        assert r.status_code == 200
        assert "LIFELINE Model Card" in r.text
        assert "attachment" in r.headers.get("content-disposition", "")


def test_analyze_duration_header(analyzed_db):
    with TestClient(app) as c:
        listing = c.get("/msme/list").json()
        mid = listing[0]["id"]
        r = c.post(f"/msme/{mid}/analyze")
        assert r.status_code == 200
        assert "x-analyze-duration-ms" in {k.lower() for k in r.headers.keys()}


def test_audit_verify_endpoint(analyzed_db):
    with TestClient(app) as c:
        r = c.get("/audit/verify")
        assert r.status_code == 200
        assert r.json()["valid"] is True
