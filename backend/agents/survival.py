"""SurvivalAgent — cash runway projection + 6-dimension health card + LightGBM/SHAP.

Enhancements:
- Integrity gating: when fraud_risk == HIGH or evidence_integrity < 40 the health
  score is WITHHELD (a fraud-flagged MSME must never look healthier than an
  honest stressed one). Confidence is capped at 40 in that case.
- Loan-type aware scoring: the overall score is a profile-weighted blend of the
  six dimensions (receivables dominate manufacturers, inflow stability dominates
  kirana, etc.).
- Server-side what-if recompute reuses the same scoring maths.
"""
from __future__ import annotations

import pickle
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from ..models import EPFORecord, GSTFiling, Invoice, MSME, Transaction
from .base import BaseAgent

RUNWAY_HORIZON_DAYS = 365
TRAILING_WINDOW_DAYS = 90
BURN_FLOOR = 500.0

# Integrity gate thresholds.
INTEGRITY_FLOOR = 40
WITHHELD_CONFIDENCE_CAP = 40

MODEL_PATH = Path(__file__).resolve().parent.parent / "data" / "model.pkl"


DIMENSIONS = [
    "cashflow_vitality",
    "receivables_stress",
    "gst_discipline",
    "payroll_stability",
    "trajectory",
    "stress_probability",
]

# Profile-specific dimension weights (must each sum to 1.0). These encode the
# PS3 requirement that different borrower profiles are scored by different
# yardsticks.
PROFILE_WEIGHTS: dict[str, dict[str, float]] = {
    "manufacturer": {
        "cashflow_vitality": 0.15,
        "receivables_stress": 0.30,
        "gst_discipline": 0.15,
        "payroll_stability": 0.10,
        "trajectory": 0.15,
        "stress_probability": 0.15,
    },
    "trader": {
        "cashflow_vitality": 0.25,
        "receivables_stress": 0.15,
        "gst_discipline": 0.20,
        "payroll_stability": 0.05,
        "trajectory": 0.15,
        "stress_probability": 0.20,
    },
    "services": {
        "cashflow_vitality": 0.25,
        "receivables_stress": 0.15,
        "gst_discipline": 0.15,
        "payroll_stability": 0.15,
        "trajectory": 0.15,
        "stress_probability": 0.15,
    },
    "kirana": {
        "cashflow_vitality": 0.35,
        "receivables_stress": 0.05,
        "gst_discipline": 0.05,
        "payroll_stability": 0.20,
        "trajectory": 0.15,
        "stress_probability": 0.20,
    },
}

PROFILE_LABELS: dict[str, str] = {
    "manufacturer": "Manufacturer — receivables-weighted model",
    "trader": "Trader — turnover & inflow-weighted model",
    "services": "Services — cashflow & payroll-weighted model",
    "kirana": "Kirana / Retail — inflow-stability-weighted model",
}

# Server-owned what-if action → feature deltas. Applied multiplicatively /
# additively to the MSME's base feature snapshot before re-scoring.
WHATIF_ACTIONS: dict[str, dict[str, Any]] = {
    "gst": {"set": {"gst_avg_filing_delay": 0.0}, "runway_days": 8},
    "buyers": {
        "mul": {"weighted_dso": 0.5, "overdue_ratio": 0.65},
        "add": {"momentum": 0.10},
        "runway_days": 22,
    },
    "diversify": {"mul": {"overdue_ratio": 0.85, "inflow_cv": 0.9}, "runway_days": 12},
    "epfo": {"mul": {"epfo_cv": 0.4}, "runway_days": 6},
    "invoice": {"set": {"gst_declared_ratio": 1.0}, "mul": {"inflow_cv": 0.95}, "runway_days": 4},
}


def _status(score: int) -> str:
    if score >= 70:
        return "green"
    if score >= 40:
        return "amber"
    return "red"


def _resolve_profile(msme: MSME) -> str:
    profile = getattr(msme, "borrower_profile", None) or "trader"
    return profile if profile in PROFILE_WEIGHTS else "trader"


class SurvivalAgent(BaseAgent):
    """Runway projection + health card with LightGBM stress probability + SHAP."""

    name = "survival"

    _MODEL_CACHE: dict[str, Any] | None = None

    def __init__(self, db, evidence: dict[str, Any] | None = None, fraud: dict[str, Any] | None = None):
        super().__init__(db)
        self.evidence = evidence or {}
        self.fraud = fraud or {}

    def analyze(self, msme_id: int) -> dict[str, Any]:
        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")

        features = self._feature_snapshot(msme_id)
        runway_days, projection = self._project_runway(msme_id, msme.opening_balance)

        dims_raw = self._dimensions(features)
        stress_prob, shap_values, top_drivers = self._stress_probability(features)
        dims_raw["stress_probability"] = int(round((1.0 - stress_prob) * 100))

        dimensions: dict[str, dict[str, Any]] = {}
        for dim_name, score in dims_raw.items():
            clamped = int(np.clip(score, 0, 100))
            dimensions[dim_name] = {
                "score": clamped,
                "status": self._dim_status(dim_name, clamped, features),
                "trend": self._dimension_trend(msme_id, dim_name),
                "explanation": self._explain(dim_name, features, shap_values),
            }

        profile = _resolve_profile(msme)
        overall_score = self._profile_overall(dims_raw, profile)
        confidence = self._confidence(features, msme)

        # Integrity gate — the fraud-credit interlock.
        fraud_risk = self.fraud.get("fraud_risk", "LOW")
        integrity = int(self.evidence.get("evidence_integrity_score", 100))
        withheld_reason = None
        if fraud_risk == "HIGH":
            withheld_reason = "Health score withheld — FraudSentinel flagged HIGH fraud risk"
        elif integrity < INTEGRITY_FLOOR:
            withheld_reason = f"Health score withheld — evidence integrity {integrity} < {INTEGRITY_FLOOR}"

        status = "OK"
        published_overall: int | None = overall_score
        if withheld_reason:
            status = "WITHHELD"
            published_overall = None
            confidence = min(confidence, WITHHELD_CONFIDENCE_CAP)

        return {
            "status": status,
            "withheld_reason": withheld_reason,
            "overall_score": published_overall,
            "overall_status": _status(overall_score) if published_overall is not None else "withheld",
            "raw_overall_score": overall_score,
            "borrower_profile": profile,
            "profile_label": PROFILE_LABELS.get(profile, profile),
            "cash_runway_days": int(runway_days),
            "dimensions": dimensions,
            "shap": {k: float(v) for k, v in shap_values.items()},
            "top_drivers": top_drivers,
            "confidence": int(confidence),
            "features": {k: float(v) for k, v in features.items()},
            "daily_balance_projection": projection[:120],
        }

    # ------------------------------------------------------------------
    # Feature engineering
    # ------------------------------------------------------------------

    def _as_of(self, txns: list[Transaction]) -> date:
        """Deterministic 'today' = latest transaction date (clock-independent)."""
        return max((t.date for t in txns), default=date(2026, 6, 30))

    def _feature_snapshot(self, msme_id: int) -> dict[str, float]:
        txns = (
            self.db.query(Transaction)
            .filter(Transaction.msme_id == msme_id)
            .order_by(Transaction.date.asc())
            .all()
        )
        gst = self.db.query(GSTFiling).filter(GSTFiling.msme_id == msme_id).all()
        invoices = self.db.query(Invoice).filter(Invoice.msme_id == msme_id).all()
        epfo = self.db.query(EPFORecord).filter(EPFORecord.msme_id == msme_id).all()
        as_of = self._as_of(txns)

        credits_by_month: dict[str, float] = defaultdict(float)
        debits_by_month: dict[str, float] = defaultdict(float)
        bounces = 0
        for t in txns:
            key = t.date.strftime("%Y-%m")
            if t.direction == "credit":
                credits_by_month[key] += float(t.amount)
            else:
                debits_by_month[key] += float(t.amount)
            if t.is_bounce:
                bounces += 1

        months = sorted(set(list(credits_by_month.keys()) + list(debits_by_month.keys())))
        inflow_series = np.array([credits_by_month.get(m, 0.0) for m in months]) if months else np.zeros(1)
        outflow_series = np.array([debits_by_month.get(m, 0.0) for m in months]) if months else np.zeros(1)

        inflow_mean = float(inflow_series.mean() or 0)
        inflow_std = float(inflow_series.std() or 0)
        inflow_cv = inflow_std / inflow_mean if inflow_mean else 1.0

        if len(inflow_series) >= 3:
            recent = inflow_series[-3:]
            older = inflow_series[-6:-3] if len(inflow_series) >= 6 else inflow_series[:-3]
            older_mean = older.mean() if older.size else recent.mean()
            trend_slope = (recent.mean() - older_mean) / max(older_mean, 1.0)
        else:
            trend_slope = 0.0

        # Receivables: distinguish outstanding (unpaid) from overdue (past due).
        overdue_total = 0.0
        weighted_dso = 0.0
        receivables_total = 0.0
        for inv in invoices:
            receivables_total += float(inv.amount)
            if inv.paid_date is None:
                days_past_due = (as_of - inv.due_date).days
                if days_past_due > 0:
                    overdue_total += float(inv.amount)
                    weighted_dso += days_past_due * float(inv.amount)
        overdue_ratio = overdue_total / max(receivables_total, 1.0)
        weighted_dso = weighted_dso / max(overdue_total, 1.0)

        if gst:
            late_days = [
                max(0, ((f.filing_date - f.due_date).days if f.filing_date and f.due_date else 0))
                for f in gst
            ]
            avg_late = float(np.mean(late_days)) if late_days else 0.0
            declared_total = sum(f.turnover_declared for f in gst)
            declared_vs_credits = declared_total / max(float(inflow_series.sum()), 1.0)
        else:
            avg_late = 0.0
            declared_vs_credits = 1.0

        if epfo:
            headcounts = np.array([e.headcount for e in epfo], dtype=float)
            epfo_cv = float(headcounts.std() / max(headcounts.mean(), 1.0))
            epfo_months = len(epfo)
        else:
            epfo_cv = 1.0
            epfo_months = 0

        net_cashflow_recent = float(inflow_series[-3:].sum() - outflow_series[-3:].sum()) if len(inflow_series) >= 3 else 0.0
        net_cashflow_older = float(inflow_series[-6:-3].sum() - outflow_series[-6:-3].sum()) if len(inflow_series) >= 6 else 0.0
        momentum = (net_cashflow_recent - net_cashflow_older) / max(abs(net_cashflow_older) or 1.0, 1.0)

        return {
            "inflow_mean": inflow_mean,
            "inflow_cv": float(inflow_cv),
            "inflow_trend_slope": float(trend_slope),
            "overdue_ratio": float(overdue_ratio),
            "weighted_dso": float(weighted_dso),
            "gst_avg_filing_delay": avg_late,
            "gst_declared_ratio": float(declared_vs_credits),
            "epfo_cv": float(epfo_cv),
            "epfo_months": float(epfo_months),
            "bounces": float(bounces),
            "momentum": float(momentum),
            "txn_count": float(len(txns)),
            "months": float(len(months)),
        }

    # ------------------------------------------------------------------
    # Runway projection
    # ------------------------------------------------------------------

    def _project_runway(self, msme_id: int, opening_balance: float) -> tuple[int, list[float]]:
        txns = (
            self.db.query(Transaction)
            .filter(Transaction.msme_id == msme_id)
            .order_by(Transaction.date.asc())
            .all()
        )
        if not txns:
            return RUNWAY_HORIZON_DAYS, [opening_balance] * RUNWAY_HORIZON_DAYS

        end_date = max(t.date for t in txns)
        start_window = end_date - timedelta(days=TRAILING_WINDOW_DAYS)
        window = [t for t in txns if t.date >= start_window]

        credits = sum(float(t.amount) for t in window if t.direction == "credit")
        debits = sum(float(t.amount) for t in window if t.direction == "debit")
        daily_net = (credits - debits) / TRAILING_WINDOW_DAYS
        organic_daily_net = daily_net

        # ``opening_balance`` is the seed's snapshot of the MSME's current
        # operating cash-in-hand. A real MSME cannot run below zero on the
        # operating account.
        current_balance = max(0.0, float(opening_balance))

        invoices = (
            self.db.query(Invoice)
            .filter(Invoice.msme_id == msme_id, Invoice.paid_date.is_(None))
            .all()
        )
        expected_by_day: dict[int, float] = defaultdict(float)
        for inv in invoices:
            days_overdue = max(0, (end_date - inv.due_date).days)
            expected_day = min(RUNWAY_HORIZON_DAYS - 1, max(30, 60 + days_overdue))
            weight = 0.85 if days_overdue < 45 else 0.45 if days_overdue < 90 else 0.15
            expected_by_day[expected_day] += float(inv.amount) * weight

        balance_series: list[float] = []
        balance = current_balance
        first_negative_day = RUNWAY_HORIZON_DAYS
        for day in range(RUNWAY_HORIZON_DAYS):
            balance += organic_daily_net
            balance += expected_by_day.get(day, 0.0)
            balance_series.append(round(balance, 2))
            if balance < 0 and first_negative_day == RUNWAY_HORIZON_DAYS:
                first_negative_day = day

        return first_negative_day, balance_series

    # ------------------------------------------------------------------
    # Dimensions + profile-weighted overall
    # ------------------------------------------------------------------

    def _dimensions(self, features: dict[str, float]) -> dict[str, int]:
        cashflow = int(
            np.clip(
                100 * (1 - min(features["inflow_cv"], 1.2)) + 15 * features["inflow_trend_slope"],
                0,
                100,
            )
        )
        receivables = int(
            np.clip(
                100 - 60 * features["overdue_ratio"] - min(features["weighted_dso"], 120) * 0.25,
                0,
                100,
            )
        )
        if features["gst_avg_filing_delay"] == 0 and features["gst_declared_ratio"] == 1.0:
            gst = 55  # neutral for unregistered
        else:
            gst = int(
                np.clip(
                    100 - features["gst_avg_filing_delay"] * 4 - abs(1 - features["gst_declared_ratio"]) * 60,
                    0,
                    100,
                )
            )
        if features["epfo_months"] == 0:
            payroll = 40
        else:
            payroll = int(np.clip(100 - features["epfo_cv"] * 80, 0, 100))

        trajectory = self._trajectory_score(features["momentum"])
        return {
            "cashflow_vitality": cashflow,
            "receivables_stress": receivables,
            "gst_discipline": gst,
            "payroll_stability": payroll,
            "trajectory": trajectory,
        }

    def _trajectory_score(self, momentum: float) -> int:
        """Piecewise so score and green/amber/red status always agree.

        momentum > +5%  → green band  [70, 100]
        -5%..+5%        → amber band  [40, 69]
        momentum < -5%  → red band    [0, 39]
        """
        if momentum > 0.05:
            return int(np.clip(70 + (momentum - 0.05) * 120, 70, 100))
        if momentum < -0.05:
            return int(np.clip(39 + (momentum + 0.05) * 120, 0, 39))
        return int(np.clip(40 + (momentum + 0.05) / 0.10 * 29, 40, 69))

    def _dim_status(self, name: str, score: int, features: dict[str, float]) -> str:
        if name == "trajectory":
            m = features["momentum"]
            if m > 0.05:
                return "green"
            if m < -0.05:
                return "red"
            return "amber"
        return _status(score)

    def _profile_overall(self, dims_raw: dict[str, int], profile: str) -> int:
        weights = PROFILE_WEIGHTS.get(profile, PROFILE_WEIGHTS["trader"])
        total = 0.0
        for dim, w in weights.items():
            total += w * float(np.clip(dims_raw.get(dim, 0), 0, 100))
        return int(round(total))

    def _dimension_trend(self, msme_id: int, dim: str) -> list[float]:
        txns = (
            self.db.query(Transaction)
            .filter(Transaction.msme_id == msme_id)
            .order_by(Transaction.date.asc())
            .all()
        )
        by_month: dict[str, float] = defaultdict(float)
        for t in txns:
            key = t.date.strftime("%Y-%m")
            sign = 1 if t.direction == "credit" else -1
            by_month[key] += sign * float(t.amount)
        months = sorted(by_month.keys())[-6:]
        series = [by_month[m] for m in months] or [0.0]
        max_abs = max(abs(v) for v in series) or 1.0
        return [round(v / max_abs, 3) for v in series]

    # ------------------------------------------------------------------
    # LightGBM stress probability + SHAP
    # ------------------------------------------------------------------

    @classmethod
    def _load_model(cls) -> dict[str, Any] | None:
        if cls._MODEL_CACHE is not None:
            return cls._MODEL_CACHE
        if not MODEL_PATH.exists():
            return None
        try:
            with open(MODEL_PATH, "rb") as f:
                cls._MODEL_CACHE = pickle.load(f)
        except Exception:
            cls._MODEL_CACHE = None
        return cls._MODEL_CACHE

    def _stress_probability(self, features: dict[str, float]) -> tuple[float, dict[str, float], list[dict[str, Any]]]:
        model_pack = self._load_model()
        feature_order = [
            "inflow_mean",
            "inflow_cv",
            "inflow_trend_slope",
            "overdue_ratio",
            "weighted_dso",
            "gst_avg_filing_delay",
            "gst_declared_ratio",
            "epfo_cv",
            "bounces",
            "momentum",
        ]
        vector = np.array([[features.get(k, 0.0) for k in feature_order]])

        if model_pack is None or "model" not in model_pack:
            prob = self._heuristic_stress(features)
            shap_values = {k: 0.0 for k in feature_order}
            drivers = [{"feature": "heuristic_only", "impact": 0.0, "direction": "neutral"}]
            return prob, shap_values, drivers

        model = model_pack["model"]
        prob = float(model.predict_proba(vector)[0][1])

        shap_values_map: dict[str, float] = {}
        drivers: list[dict[str, Any]] = []
        explainer = model_pack.get("explainer")
        if explainer is not None:
            try:
                sv = explainer.shap_values(vector)
                sv_arr = np.asarray(sv, dtype=object) if isinstance(sv, list) else np.asarray(sv)
                if isinstance(sv, list):
                    sv_arr = np.asarray(sv[1] if len(sv) > 1 else sv[0])
                while sv_arr.ndim > 1:
                    if sv_arr.shape[-1] == 2 and sv_arr.ndim == 3:
                        sv_arr = sv_arr[..., 1]
                    else:
                        sv_arr = sv_arr[0]
                sv_row = np.asarray(sv_arr, dtype=float).flatten()[: len(feature_order)]
                for name, val in zip(feature_order, sv_row):
                    shap_values_map[name] = float(val)
                ranked = sorted(shap_values_map.items(), key=lambda kv: abs(kv[1]), reverse=True)[:5]
                for name, val in ranked:
                    drivers.append(
                        {
                            "feature": name,
                            "impact": round(float(val), 4),
                            "direction": "increase_stress" if val > 0 else "decrease_stress",
                            "human": HUMAN_FEATURE_NAMES.get(name, name),
                        }
                    )
            except Exception as exc:
                shap_values_map = {k: 0.0 for k in feature_order}
                drivers.append({"feature": "shap_error", "impact": 0.0, "direction": "neutral", "human": str(exc)[:60]})
        else:
            shap_values_map = {k: 0.0 for k in feature_order}
        if not drivers:
            drivers.append({"feature": "insufficient_signal", "impact": 0.0, "direction": "neutral"})
        return prob, shap_values_map, drivers

    def _stress_prob_only(self, features: dict[str, float]) -> float:
        """Fast distress probability (no SHAP) — used by the what-if recompute."""
        model_pack = self._load_model()
        if model_pack is None or "model" not in model_pack:
            return self._heuristic_stress(features)
        feature_order = model_pack.get("feature_order") or [
            "inflow_mean", "inflow_cv", "inflow_trend_slope", "overdue_ratio",
            "weighted_dso", "gst_avg_filing_delay", "gst_declared_ratio",
            "epfo_cv", "bounces", "momentum",
        ]
        vector = np.array([[features.get(k, 0.0) for k in feature_order]])
        try:
            return float(model_pack["model"].predict_proba(vector)[0][1])
        except Exception:
            return self._heuristic_stress(features)

    def _heuristic_stress(self, features: dict[str, float]) -> float:
        raw = (
            0.35 * features["overdue_ratio"]
            + 0.20 * min(features["inflow_cv"], 1.2)
            + 0.15 * min(features["gst_avg_filing_delay"] / 30, 1.0)
            + 0.15 * min(features["bounces"] / 5, 1.0)
            - 0.20 * np.tanh(features["momentum"])
        )
        return float(np.clip(0.5 + raw, 0.05, 0.95))

    # ------------------------------------------------------------------
    # Confidence + explanations
    # ------------------------------------------------------------------

    def _confidence(self, features: dict[str, float], msme: MSME) -> int:
        conf = 100
        if features["gst_avg_filing_delay"] == 0 and features["gst_declared_ratio"] == 1.0:
            conf -= 20  # no GST filings
        if features["epfo_months"] == 0:
            conf -= 15
        if features["txn_count"] < 100:
            conf -= 10
        if features["months"] < 6:
            conf -= 20
        return max(20, min(100, conf))

    def _explain(self, dim: str, features: dict[str, float], shap: dict[str, float]) -> str:
        canned = {
            "cashflow_vitality": (
                f"Inflow variability CV={features['inflow_cv']:.2f}; "
                f"trend {features['inflow_trend_slope']:+.1%}."
            ),
            "receivables_stress": (
                f"{int(features['overdue_ratio']*100)}% of receivables overdue; "
                f"weighted DSO {int(features['weighted_dso'])} days."
            ),
            "gst_discipline": (
                f"Avg filing delay {features['gst_avg_filing_delay']:.1f} days; "
                f"declared/actual ratio {features['gst_declared_ratio']:.2f}."
            ),
            "payroll_stability": (
                f"{int(features['epfo_months'])} EPFO months on record; "
                f"headcount CV {features['epfo_cv']:.2f}."
            ),
            "trajectory": f"3-month momentum {features['momentum']:+.1%} vs prior period.",
            "stress_probability": "Model-based distress probability derived from all features.",
        }
        return canned.get(dim, "")

    # ------------------------------------------------------------------
    # What-if recompute (server-side)
    # ------------------------------------------------------------------

    def whatif(self, msme_id: int, actions: list[str], boost: float = 0.0) -> dict[str, Any]:
        """Re-score the MSME with a set of Grow-Path actions applied.

        Returns the recomputed overall score, runway, and eligible ticket. This
        is the real server-side recompute that replaces the client approximation.
        """
        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")

        base_features = self._feature_snapshot(msme_id)
        modified = dict(base_features)
        runway_delta = 0
        applied: list[str] = []
        for action in actions:
            spec = WHATIF_ACTIONS.get(action)
            if not spec:
                continue
            applied.append(action)
            for k, v in spec.get("set", {}).items():
                modified[k] = float(v)
            for k, factor in spec.get("mul", {}).items():
                modified[k] = float(modified.get(k, 0.0)) * float(factor)
            for k, delta in spec.get("add", {}).items():
                modified[k] = float(modified.get(k, 0.0)) + float(delta)
            runway_delta += int(spec.get("runway_days", 0))

        # Slider boost: 0-30 → up to +60 runway days and score nudge.
        boost = max(0.0, min(30.0, float(boost)))
        runway_delta += int(boost * 2)

        dims_raw = self._dimensions(modified)
        stress_prob = self._stress_prob_only(modified)
        dims_raw["stress_probability"] = int(round((1.0 - stress_prob) * 100))
        profile = _resolve_profile(msme)
        overall = self._profile_overall(dims_raw, profile)

        base_runway, _ = self._project_runway(msme_id, msme.opening_balance)
        new_runway = int(min(RUNWAY_HORIZON_DAYS, base_runway + runway_delta))

        # Eligible ticket scales with health: healthier → larger pre-approved line.
        inflow = base_features["inflow_mean"]
        eligible = min(50_00_000.0, max(0.0, inflow * 1.5 * (overall / 100.0)))

        return {
            "applied_actions": applied,
            "boost": boost,
            "overall_score": overall,
            "overall_status": _status(overall),
            "cash_runway_days": new_runway,
            "runway_before": int(base_runway),
            "eligible_ticket_inr": round(eligible, 2),
        }


HUMAN_FEATURE_NAMES = {
    "inflow_mean": "average monthly inflow",
    "inflow_cv": "inflow variability",
    "inflow_trend_slope": "inflow trend",
    "overdue_ratio": "share of overdue receivables",
    "weighted_dso": "days-sales-outstanding",
    "gst_avg_filing_delay": "GST filing delay",
    "gst_declared_ratio": "GST declared vs bank credits",
    "epfo_cv": "payroll variability",
    "bounces": "cheque bounces",
    "momentum": "3-month cashflow momentum",
}
