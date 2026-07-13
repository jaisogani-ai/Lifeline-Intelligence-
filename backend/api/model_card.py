"""Model Governance Pack — Model Card generator (JSON + markdown)."""
from __future__ import annotations

import pickle
from datetime import datetime
from pathlib import Path
from typing import Any

from ..agents.governance import GovernanceLedger
from ..agents.survival import MODEL_PATH


FEATURE_METADATA = [
    ("inflow_mean", "float", "Trailing average monthly bank inflows"),
    ("inflow_cv", "float", "Coefficient of variation of monthly inflows"),
    ("inflow_trend_slope", "float", "Slope of inflows in the last 3 vs prior 3 months"),
    ("overdue_ratio", "float", "Overdue receivables / total receivables"),
    ("weighted_dso", "float", "Amount-weighted days sales outstanding on overdue invoices"),
    ("gst_avg_filing_delay", "float", "Average GST filing delay in days"),
    ("gst_declared_ratio", "float", "GST declared turnover / bank credits"),
    ("epfo_cv", "float", "Coefficient of variation of monthly EPFO headcount"),
    ("bounces", "float", "Count of cheque bounces in the trailing 12 months"),
    ("momentum", "float", "Change in net cashflow (last 3 mo vs prior 3 mo)"),
]

KNOWN_LIMITATIONS = [
    "Calibrated on synthetic sandbox data derived from 5 personas; not for production credit decisions.",
    "Labels are self-consistent (derived from projected balance) — no real distress ground truth.",
    "Model is a single LightGBM classifier; ensemble variance is not surfaced.",
    "Does not adjust for macroeconomic covariates (interest-rate regime, sector-specific shocks).",
    "Confidence score adjusts confidence only, not the underlying score.",
]

FAIRNESS_NOTE = (
    "No demographic features (age, gender, caste, religion) are used. Identity fields (PAN/GSTIN/Udyam) "
    "are used only for entity-consistency checks and are hashed into the audit chain. The model is "
    "calibrated to punish thin-file only through confidence, not through score reduction."
)


def _shap_global_importance() -> dict[str, float]:
    if not MODEL_PATH.exists():
        return {name: 0.0 for name, _, _ in FEATURE_METADATA}
    try:
        with open(MODEL_PATH, "rb") as f:
            pack = pickle.load(f)
    except Exception:
        return {name: 0.0 for name, _, _ in FEATURE_METADATA}
    importance = pack.get("global_importance", {})
    if importance:
        return {k: round(float(v), 4) for k, v in importance.items()}
    return {name: 0.0 for name, _, _ in FEATURE_METADATA}


def build_model_card() -> dict[str, Any]:
    ledger = GovernanceLedger()
    verify = ledger.verify()
    head = ledger.head() or {}
    return {
        "model_type": "LightGBM binary classifier (distress within 12 months)",
        "training_data": (
            "5 seeded MSME personas × 12 monthly snapshots × noise-augmented replicas "
            "(~600 rows). Labels: will_balance_negative_within_12mo based on trailing "
            "burn projection. Synthetic sandbox only — no production data used."
        ),
        "features": [
            {"name": name, "type": ftype, "description": desc}
            for name, ftype, desc in FEATURE_METADATA
        ],
        "shap_global_importance": _shap_global_importance(),
        "known_limitations": KNOWN_LIMITATIONS,
        "fairness_note": FAIRNESS_NOTE,
        "hash_chain_head": {
            "index": head.get("index"),
            "sha256": head.get("sha256"),
            "chain_valid": verify["valid"],
            "chain_length": verify["length"],
        },
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


def build_model_card_markdown() -> str:
    card = build_model_card()
    lines: list[str] = []
    lines.append("# LIFELINE Model Card")
    lines.append("")
    lines.append(f"_Generated: {card['generated_at']}_")
    lines.append("")
    lines.append("## Model")
    lines.append(f"- **Type:** {card['model_type']}")
    lines.append("")
    lines.append("## Training data")
    lines.append(card["training_data"])
    lines.append("")
    lines.append("## Features")
    lines.append("| Feature | Type | Description |")
    lines.append("|---|---|---|")
    for f in card["features"]:
        lines.append(f"| `{f['name']}` | {f['type']} | {f['description']} |")
    lines.append("")
    lines.append("## Global SHAP importance")
    lines.append("| Feature | Mean\\|SHAP\\| |")
    lines.append("|---|---|")
    for k, v in sorted(card["shap_global_importance"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| `{k}` | {v} |")
    lines.append("")
    lines.append("## Known limitations")
    for lim in card["known_limitations"]:
        lines.append(f"- {lim}")
    lines.append("")
    lines.append("## Fairness note")
    lines.append(card["fairness_note"])
    lines.append("")
    lines.append("## Governance chain stamp")
    head = card["hash_chain_head"]
    lines.append(f"- Chain head index: `{head.get('index')}`")
    lines.append(f"- Chain head SHA-256: `{head.get('sha256')}`")
    lines.append(f"- Chain valid: **{head.get('chain_valid')}**")
    lines.append(f"- Chain length: {head.get('chain_length')}")
    lines.append("")
    return "\n".join(lines)
