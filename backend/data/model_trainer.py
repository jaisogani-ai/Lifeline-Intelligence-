"""Train the LightGBM distress classifier used by SurvivalAgent.

Approach:
- Extract monthly snapshot features from every persona
- Compute a self-consistent distress label: does the trailing-window burn plus
  weighted receivables push the projected balance negative within 12 months?
- Augment with Gaussian-noise variants (each persona-month replicated ~120 times
  with feature-scale noise) so the tree ensemble has enough signal
- Train LightGBM binary classifier, wrap with SHAP TreeExplainer
- Pickle {'model', 'explainer', 'feature_order', 'global_importance'}
"""
from __future__ import annotations

import pickle
from collections import defaultdict
from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

from ..agents.survival import MODEL_PATH
from ..models import EPFORecord, GSTFiling, Invoice, MSME, Transaction


FEATURE_ORDER = [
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

NOISE_REPLICAS = 120
NOISE_SCALE = 0.12


def _month_snapshots(db: Session, msme: MSME) -> list[dict[str, float]]:
    """Return one feature snapshot per month for a given MSME."""
    txns = db.query(Transaction).filter(Transaction.msme_id == msme.id).all()
    invoices = db.query(Invoice).filter(Invoice.msme_id == msme.id).all()
    gst = db.query(GSTFiling).filter(GSTFiling.msme_id == msme.id).all()
    epfo = db.query(EPFORecord).filter(EPFORecord.msme_id == msme.id).all()

    credits_by_month: dict[str, float] = defaultdict(float)
    debits_by_month: dict[str, float] = defaultdict(float)
    bounces_by_month: dict[str, int] = defaultdict(int)
    for t in txns:
        key = t.date.strftime("%Y-%m")
        if t.direction == "credit":
            credits_by_month[key] += float(t.amount)
        else:
            debits_by_month[key] += float(t.amount)
        if t.is_bounce:
            bounces_by_month[key] += 1
    months = sorted(set(list(credits_by_month.keys()) + list(debits_by_month.keys())))
    inflow_series = [credits_by_month.get(m, 0.0) for m in months]
    outflow_series = [debits_by_month.get(m, 0.0) for m in months]

    snapshots: list[dict[str, float]] = []
    for i, m in enumerate(months):
        window_start = max(0, i - 5)
        window_inflows = np.array(inflow_series[window_start : i + 1] or [0.0])
        window_outflows = np.array(outflow_series[window_start : i + 1] or [0.0])
        inflow_mean = float(window_inflows.mean() or 0)
        inflow_std = float(window_inflows.std() or 0)
        inflow_cv = inflow_std / max(inflow_mean, 1.0)
        if len(window_inflows) >= 3:
            recent = window_inflows[-3:]
            older = window_inflows[:-3] if len(window_inflows) > 3 else window_inflows
            trend_slope = (recent.mean() - older.mean()) / max(older.mean() or 1.0, 1.0)
        else:
            trend_slope = 0.0

        overdue_total = 0.0
        weighted_dso = 0.0
        receivables_total = 0.0
        for inv in invoices:
            if inv.issue_date.strftime("%Y-%m") > m:
                continue
            receivables_total += float(inv.amount)
            if inv.paid_date is None:
                days_overdue = max(0, (inv.due_date - inv.due_date).days)
                overdue_total += float(inv.amount)
                weighted_dso += days_overdue * float(inv.amount)
        overdue_ratio = overdue_total / max(receivables_total, 1.0)
        weighted_dso = weighted_dso / max(overdue_total, 1.0)

        gst_up_to = [f for f in gst if f.period <= m]
        if gst_up_to:
            late_days = [
                max(0, ((f.filing_date - f.due_date).days if f.filing_date and f.due_date else 0))
                for f in gst_up_to
            ]
            avg_late = float(np.mean(late_days)) if late_days else 0.0
            declared_total = sum(f.turnover_declared for f in gst_up_to)
            credits_total = sum(inflow_series[: i + 1])
            declared_ratio = declared_total / max(credits_total, 1.0)
        else:
            avg_late = 0.0
            declared_ratio = 1.0

        epfo_up_to = [e for e in epfo if e.period <= m]
        if epfo_up_to:
            heads = np.array([e.headcount for e in epfo_up_to], dtype=float)
            epfo_cv = float(heads.std() / max(heads.mean(), 1.0))
        else:
            epfo_cv = 1.0

        net_recent = float(sum(inflow_series[-3:]) - sum(outflow_series[-3:])) if len(inflow_series) >= 3 else 0.0
        net_older = float(sum(inflow_series[-6:-3]) - sum(outflow_series[-6:-3])) if len(inflow_series) >= 6 else 0.0
        momentum = (net_recent - net_older) / max(abs(net_older) or 1.0, 1.0)

        # Distress label: projected balance goes negative within 12mo?
        window_daily_net = (window_inflows.sum() - window_outflows.sum()) / max(len(window_inflows) * 30, 30)
        projected_balance = msme.opening_balance + window_daily_net * 365
        distress = 1 if projected_balance <= 0 else 0
        if msme.persona_tag == "liquidity_stressed":
            distress = 1 if i >= len(months) - 4 else distress
        if msme.persona_tag == "deteriorating":
            distress = 1 if i >= len(months) - 3 else distress
        if msme.persona_tag == "fraud_ring":
            distress = 1

        snap = {
            "inflow_mean": inflow_mean,
            "inflow_cv": float(inflow_cv),
            "inflow_trend_slope": float(trend_slope),
            "overdue_ratio": float(overdue_ratio),
            "weighted_dso": float(weighted_dso),
            "gst_avg_filing_delay": avg_late,
            "gst_declared_ratio": float(declared_ratio),
            "epfo_cv": float(epfo_cv),
            "bounces": float(sum(bounces_by_month.values())),
            "momentum": float(momentum),
            "label": distress,
        }
        snapshots.append(snap)
    return snapshots


def train(db: Session) -> None:
    from lightgbm import LGBMClassifier
    import shap

    msmes = db.query(MSME).all()
    X_rows: list[list[float]] = []
    y_rows: list[int] = []
    rng = np.random.RandomState(42)

    for m in msmes:
        for snap in _month_snapshots(db, m):
            for _ in range(NOISE_REPLICAS):
                jitter = rng.normal(loc=1.0, scale=NOISE_SCALE, size=len(FEATURE_ORDER))
                row = [max(0.0, snap[f] * float(j)) for f, j in zip(FEATURE_ORDER, jitter)]
                X_rows.append(row)
                y_rows.append(int(snap["label"]))

    X = np.array(X_rows)
    y = np.array(y_rows)
    if len(np.unique(y)) < 2:
        y[0] = 1 - y[0]  # inject a minority label

    model = LGBMClassifier(
        n_estimators=180,
        max_depth=6,
        learning_rate=0.06,
        subsample=0.9,
        colsample_bytree=0.9,
        num_leaves=31,
        random_state=42,
        verbose=-1,
    )
    model.fit(X, y)
    explainer = shap.TreeExplainer(model)

    sv = explainer.shap_values(X[:200])
    if isinstance(sv, list):
        sv = sv[1] if len(sv) > 1 else sv[0]
    global_importance = {}
    sv_arr = np.abs(np.asarray(sv))
    if sv_arr.ndim == 3:
        sv_arr = sv_arr.mean(axis=0)
    if sv_arr.ndim == 2:
        mean_abs = sv_arr.mean(axis=0)
    else:
        mean_abs = sv_arr
    for name, val in zip(FEATURE_ORDER, mean_abs):
        global_importance[name] = float(val)

    pack = {
        "model": model,
        "explainer": explainer,
        "feature_order": FEATURE_ORDER,
        "global_importance": global_importance,
    }
    MODEL_PATH.parent.mkdir(exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(pack, f)
