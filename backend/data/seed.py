"""Seed script: (re)creates the DB, generates personas, trains the model, warms cache.

Usage (from ``lifeline/backend``):

    python -m data.seed              # seeds everything
    python -m data.seed --skip-model  # skip the LightGBM training step
    python -m data.seed --skip-warm   # skip explainer cache pre-warm
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy.orm import Session

# Allow direct invocation via `python -m data.seed`
CURRENT = Path(__file__).resolve()
PARENT = CURRENT.parent.parent
if str(PARENT.parent) not in sys.path:
    sys.path.insert(0, str(PARENT.parent))

from backend import config  # noqa: F401  — loads backend/.env (ANTHROPIC_API_KEY)
from backend.agents.governance import CHAIN_PATH, GovernanceLedger
from backend.agents.orchestrator import Orchestrator
from backend.data.generator import PersonaGenerator, persist
from backend.data.model_trainer import train as train_model
from backend.models import Base, MSME, SessionLocal, engine
from backend.models.db import DEFAULT_DB_PATH


def _reset_disk_state() -> None:
    if DEFAULT_DB_PATH.exists():
        DEFAULT_DB_PATH.unlink()
    if CHAIN_PATH.exists():
        CHAIN_PATH.unlink()
    cache = PARENT / "data" / "explainer_cache.json"
    if cache.exists():
        cache.unlink()
    model = PARENT / "data" / "model.pkl"
    if model.exists():
        model.unlink()


def _seed_data(db: Session) -> None:
    generator = PersonaGenerator()
    generated = generator.build_all()
    persist(db, generated)


def _warm_pipeline(db: Session) -> None:
    orchestrator = Orchestrator(db)
    msmes = db.query(MSME).order_by(MSME.id.asc()).all()
    for m in msmes:
        orchestrator.run(m.id)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-model", action="store_true", help="Skip LightGBM training")
    parser.add_argument("--skip-warm", action="store_true", help="Skip explainer cache warmup")
    args = parser.parse_args()

    _reset_disk_state()
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print("[seed] Generating personas…")
        _seed_data(db)

        if not args.skip_model:
            print("[seed] Training LightGBM distress model…")
            train_model(db)
        else:
            print("[seed] Skipping model training (heuristic fallback in effect)")

        if not args.skip_warm:
            print("[seed] Warming pipeline + explainer cache…")
            _warm_pipeline(db)
        else:
            print("[seed] Skipping cache warmup")
    finally:
        db.close()
    print("[seed] Done.")


if __name__ == "__main__":
    main()
