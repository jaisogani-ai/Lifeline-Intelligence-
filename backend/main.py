"""FastAPI entry point for LIFELINE."""
from __future__ import annotations

from pathlib import Path

from . import config  # noqa: F401  — loads backend/.env before agents read secrets
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .models import Base, engine

app = FastAPI(
    title="LIFELINE ULI/OCEN Integration Spec",
    description=(
        "LIFELINE is an MSME financial-health platform built for IDBI Innovate 2026 (PS3). "
        "It exposes a deterministic multi-agent analysis pipeline behind a governance hash-chain, "
        "designed for integration with IDBI's i-MSME Express workflow."
    ),
    version="1.0.0",
    contact={"name": "LIFELINE Team"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Analyze-Duration-Ms"],
)

Base.metadata.create_all(bind=engine)
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "lifeline"}


# Single-container deployment (HF Spaces / Render / Docker): serve the built
# React frontend from the same origin. API routes above take precedence.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
