"""Shared pytest fixtures.

Every disk-touching module is redirected into a per-session tmp directory so
tests never read from or write to the production DB / audit chain / cache.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@pytest.fixture(scope="session", autouse=True)
def _test_env(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("lifeline_db")
    db_path = tmp_dir / "test.db"
    chain_path = tmp_dir / "audit_chain.jsonl"
    cache_path = tmp_dir / "explainer_cache.json"

    os.environ["LIFELINE_DB_URL"] = f"sqlite:///{db_path}"
    # Keep the test suite hermetic — never call the Anthropic API in tests,
    # even if a real key is present in backend/.env. Forces template fallback.
    os.environ.pop("ANTHROPIC_API_KEY", None)

    real_model = BACKEND_DIR / "data" / "model.pkl"
    tmp_model = tmp_dir / "model.pkl"
    if real_model.exists():
        shutil.copy(real_model, tmp_model)

    # Patch every module-level path constant.
    import backend.agents.governance as gov_mod
    import backend.agents.explainer as expl_mod
    import backend.agents.survival as surv_mod

    gov_mod.CHAIN_PATH = chain_path
    expl_mod.CACHE_PATH = cache_path
    surv_mod.MODEL_PATH = tmp_model
    surv_mod.SurvivalAgent._MODEL_CACHE = None

    # Rebuild the engine and rebind every re-exported binding.
    import backend.models.db as db_module
    import backend.models as models_pkg
    from backend.models import Base

    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )
    SessionLocal = sessionmaker(bind=engine)

    db_module.engine = engine
    db_module.SessionLocal = SessionLocal
    models_pkg.engine = engine
    models_pkg.SessionLocal = SessionLocal

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    session = SessionLocal()
    try:
        from backend.data.generator import PersonaGenerator, persist

        persist(session, PersonaGenerator().build_all())
    finally:
        session.close()

    # Override the FastAPI get_db dependency.
    import backend.main as main_module
    from backend.models.db import get_db

    def _override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    main_module.app.dependency_overrides[get_db] = _override_get_db
    yield
    main_module.app.dependency_overrides.clear()


@pytest.fixture()
def db():
    from backend.models.db import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="session")
def analyzed_db(_test_env):
    from backend.agents.orchestrator import Orchestrator
    from backend.models.db import SessionLocal
    from backend.models import MSME

    session = SessionLocal()
    try:
        orchestrator = Orchestrator(session)
        for m in session.query(MSME).all():
            orchestrator.run(m.id)
    finally:
        session.close()
    return True
