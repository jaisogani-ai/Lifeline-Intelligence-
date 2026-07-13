"""Pydantic response/request models for the LIFELINE HTTP API."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class MSMEBrief(BaseModel):
    """Compact MSME summary for the portfolio list view."""

    id: int
    slug: str
    legal_name: str
    sector: str
    location: str
    thin_file: bool
    persona_tag: str


class Finding(BaseModel):
    """A single evidence finding surfaced by an agent."""

    severity: str
    code: str
    message: str


class EvidenceResult(BaseModel):
    evidence_integrity_score: int
    findings: list[Finding]


class FraudResult(BaseModel):
    fraud_risk: str
    cycles: list[list[str]]
    burst_months: list[str]
    round_number_ratio: float
    evidence: list[dict[str, Any]]


class DimensionScore(BaseModel):
    score: int
    status: str
    trend: list[float]
    explanation: str


class SurvivalResult(BaseModel):
    cash_runway_days: int
    dimensions: dict[str, DimensionScore]
    shap: dict[str, float]
    top_drivers: list[dict[str, Any]]
    confidence: int
    daily_balance_projection: list[float] = Field(default_factory=list)


class BuyerInfo(BaseModel):
    name: str
    avg_delay_days: int
    delay_trend: float
    concentration: float
    receivables_outstanding: float
    risk_score: int
    status: str


class BuyerGraphResult(BaseModel):
    buyers: list[BuyerInfo]
    concentration_warning: bool
    total_receivables: float
    total_overdue: float


class RescueRecommendation(BaseModel):
    product: str
    action: str
    eligible_amount: float
    tenor_months: int
    reason_chain: list[str]
    required_docs: list[str]
    projected_runway_after: int | None = None


class RescueResult(BaseModel):
    recommendations: list[RescueRecommendation]
    decision: str


class RescueSimulateRequest(BaseModel):
    product: str
    amount: float | None = None


class RescueSimulateResponse(BaseModel):
    product: str
    amount_applied: float
    runway_before: int
    runway_after: int


class ExplanationResult(BaseModel):
    msme_explanation_hi: str
    rm_brief: dict[str, Any]
    source: str


class PipelineStep(BaseModel):
    agent: str
    status: str
    duration_ms: int
    started_at: str


class PipelineResult(BaseModel):
    msme_id: int
    steps: list[PipelineStep]
    total_duration_ms: int
    completed_at: str


class HealthCardResult(BaseModel):
    msme: MSMEBrief
    overall_score: int
    overall_status: str
    cash_runway_days: int
    confidence: int
    dimensions: dict[str, DimensionScore]
    evidence_integrity_score: int
    fraud_risk: str


class PortfolioSummary(BaseModel):
    financeable_receivables_lakhs: float
    fraud_exposure_blocked_lakhs: float
    rescued_count: int
    ntc_onboarded_count: int
    portfolio_size: int
    generated_at: str


class AuditBlock(BaseModel):
    index: int
    ts: str
    agent: str
    msme_id: int | None
    input_hash: str
    output_hash: str
    prev_hash: str
    sha256: str


class AuditVerifyResult(BaseModel):
    valid: bool
    length: int
    broken_at: int | None
    head_hash: str | None


class ModelCard(BaseModel):
    model_type: str
    training_data: str
    features: list[dict[str, str]]
    shap_global_importance: dict[str, float]
    known_limitations: list[str]
    fairness_note: str
    hash_chain_head: dict[str, Any]
    generated_at: str
