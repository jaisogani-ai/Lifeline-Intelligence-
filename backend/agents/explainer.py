"""ExplainerAgent — Claude vernacular layer with graceful template fallback.

Order of operations:
1. Compute a deterministic cache key from the input snapshot.
2. If the key exists in ``data/explainer_cache.json``, return the cached payload.
3. If ``ANTHROPIC_API_KEY`` is set, try the Anthropic Messages API with a hard
   5-second timeout. On success, cache and return.
4. On ANY failure (missing key, network, quota, timeout, parse error), fall back
   to a locally-generated template. The demo NEVER depends on the network.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from .base import BaseAgent

CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "explainer_cache.json"
# Cost rule: ONLY these two models are ever allowed. Anything else configured
# in the environment is clamped to the cheap default (Haiku 4.5).
ALLOWED_MODELS = {
    "claude-sonnet-5",  # higher quality
    "claude-haiku-4-5-20251001",  # cheapest — default
}
DEFAULT_MODEL = "claude-haiku-4-5-20251001"


def _resolve_model() -> str:
    requested = os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL).strip()
    return requested if requested in ALLOWED_MODELS else DEFAULT_MODEL


ANTHROPIC_MODEL = _resolve_model()

# Last live-call failure reason (for diagnostics; never contains the key).
LAST_ERROR: str | None = None


def _set_last_error(msg: str | None) -> None:
    global LAST_ERROR
    LAST_ERROR = msg
# Generous timeout: live calls happen at seed/warm time and are cached to disk.
# The live demo always reads the cache, so it never waits on the network.
ANTHROPIC_TIMEOUT_S = 20


class ExplainerAgent(BaseAgent):
    """Generates a Hinglish MSME explanation and a structured RM brief."""

    name = "explainer"

    def __init__(self, db, evidence, fraud, survival, buyers, rescue):
        super().__init__(db)
        self.payload = {
            "evidence": evidence,
            "fraud": fraud,
            "survival": survival,
            "buyers": buyers,
            "rescue": rescue,
        }
        self.msme_slug: str | None = None

    def analyze(self, msme_id: int) -> dict[str, Any]:
        from ..models import MSME

        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")
        self.msme_slug = msme.slug
        cache = _load_cache()
        key = self._cache_key(msme.slug)

        if key in cache:
            payload = dict(cache[key])
            payload["source"] = payload.get("source", "cache")
            return payload

        # Try Anthropic; on any failure fall back to templates.
        result = self._try_anthropic(msme.slug)
        if result is None:
            result = self._templated(msme.slug)

        cache[key] = result
        _write_cache(cache)
        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _cache_key(self, slug: str) -> str:
        blob = json.dumps(
            {
                "slug": slug,
                "runway": self.payload["survival"].get("cash_runway_days"),
                "fraud_risk": self.payload["fraud"].get("fraud_risk"),
                "integrity": self.payload["evidence"].get("evidence_integrity_score"),
                "confidence": self.payload["survival"].get("confidence"),
            },
            sort_keys=True,
        ).encode()
        return hashlib.sha256(blob).hexdigest()[:32]

    def _try_anthropic(self, slug: str) -> dict[str, Any] | None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return None
        try:
            from anthropic import Anthropic  # type: ignore

            client = Anthropic(api_key=api_key, timeout=ANTHROPIC_TIMEOUT_S)
            msg = client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=2500,
                system=(
                    "You are a warm, precise relationship-manager assistant at IDBI Bank. "
                    "You ALWAYS reply with a single strict JSON object and nothing else — "
                    "no markdown, no code fences, no commentary before or after. "
                    "Start your reply with '{' and end it with '}'."
                ),
                messages=[{"role": "user", "content": self._prompt()}],
            )
            text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
            payload = self._parse_json(text)
            if payload is None:
                _set_last_error(f"parse_failed: raw[:120]={text[:120]!r}")
                return None
            if "msme_explanation_hi" not in payload or "rm_brief" not in payload:
                _set_last_error(f"missing_keys: got={list(payload.keys())}")
                return None
            payload["source"] = "anthropic"
            _set_last_error(None)
            return payload
        except Exception as exc:
            # Never log the key; exception text from the SDK does not contain it.
            _set_last_error(f"{type(exc).__name__}: {str(exc)[:200]}")
            return None

    @staticmethod
    def _parse_json(text: str) -> dict[str, Any] | None:
        """Tolerant JSON extraction — survives markdown fences and stray prose."""
        candidate = text.strip()
        try:
            return json.loads(candidate)
        except Exception:
            pass
        # Outermost {...} span handles ```json fences, prose wrappers, etc.
        start, end = candidate.find("{"), candidate.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(candidate[start : end + 1])
            except Exception:
                return None
        return None

    def _prompt(self) -> str:
        # Compact summary only — never the raw payload (the fraud graph alone
        # can be hundreds of nodes and would blow the request size).
        p = self.payload
        sv, ev, fr, bu, rc = p["survival"], p["evidence"], p["fraud"], p["buyers"], p["rescue"]
        compact = {
            "evidence_integrity": ev.get("evidence_integrity_score"),
            "findings": [f.get("message") for f in ev.get("findings", [])][:5],
            "fraud_risk": fr.get("fraud_risk"),
            "fraud_rings_detected": len(fr.get("cycles", [])),
            "health_status": sv.get("status"),
            "overall_score": sv.get("overall_score"),
            "cash_runway_days": sv.get("cash_runway_days"),
            "confidence_pct": sv.get("confidence"),
            "dimension_scores": {k: v.get("score") for k, v in (sv.get("dimensions") or {}).items()},
            "total_receivables": bu.get("total_receivables"),
            "total_overdue": bu.get("total_overdue"),
            "top_buyers": [
                {"name": b["name"], "avg_delay_days": b["avg_delay_days"], "outstanding": b["receivables_outstanding"]}
                for b in bu.get("buyers", [])[:3]
            ],
            "decision": rc.get("decision"),
            "recommendations": [
                {"product": r["product"], "eligible_amount": r["eligible_amount"], "reasons": r["reason_chain"][:3]}
                for r in rc.get("recommendations", [])[:2]
            ],
        }
        return (
            "Analyse this MSME and return a JSON object with EXACTLY these keys:\n"
            '  "msme_explanation_hi": 3-4 warm, non-judgemental Hinglish sentences for the MSME '
            "owner explaining their score and the top 2 fixes (simple words, no jargon),\n"
            '  "rm_brief": an object with "summary_5_lines" (array of 5 strings), "risk_flags" '
            '(array of strings), "missing_docs" (array of strings), "recommended_action" (string), '
            'and "sanction_paragraph" (a short draft sanction-note paragraph).\n'
            "Only use numbers present in the input; never invent figures.\n\n"
            "MSME analysis:\n"
            + json.dumps(compact, default=str)
        )

    def _templated(self, slug: str) -> dict[str, Any]:
        runway = int(self.payload["survival"].get("cash_runway_days", 0))
        fraud_risk = self.payload["fraud"].get("fraud_risk", "LOW")
        integrity = int(self.payload["evidence"].get("evidence_integrity_score", 0))
        confidence = int(self.payload["survival"].get("confidence", 0))
        top_recs = self.payload["rescue"].get("recommendations", [])
        product = top_recs[0]["product"] if top_recs else "Portfolio Monitoring"

        overdue = float(self.payload["buyers"].get("total_overdue", 0.0))
        concentration_warning = self.payload["buyers"].get("concentration_warning", False)

        # MSME-facing Hinglish
        if fraud_risk == "HIGH":
            msme_hi = (
                "Aapki kuch transactions me anomaly milli hai — humein aur documents chahiye. "
                "Kripya branch se sampark karein, hum saath milke sort karenge."
            )
        elif runway < 60:
            top_action = "Buyers se jaldi payment collect karein ya invoice discounting ka use karein"
            msme_hi = (
                f"Aapka cash runway {runway} din ka hai — thoda tight hai, lekin sambhal jayega. "
                f"Sabse pehla step: {top_action}. "
                f"IDBI ki {product} facility se {int(top_recs[0].get('eligible_amount', 0)/1e5)}L tak "
                "turant liquidity mil sakti hai."
            )
        elif slug == "anita":
            msme_hi = (
                "Aapki kirana shop ka cashflow steady dikh raha hai — bahut acchi baat hai. "
                "Formal credit history nahi hai, lekin IDBI CGTMSE ke through starter loan bina "
                "collateral ke mil sakta hai. UPI history hi aapki reputation ban rahi hai."
            )
        else:
            msme_hi = (
                f"Aapka business abhi healthy zone me hai, runway lagbhag {runway} din ka hai. "
                "GST filings time pe rakhein, aur top buyers pe concentration kam karte rahein. "
                "Aage badhne ke liye credit line ke liye eligible hain."
            )

        # RM brief
        risk_flags = []
        for f in self.payload["evidence"].get("findings", []):
            if f.get("severity") in ("high", "critical"):
                risk_flags.append(f.get("message"))
        if fraud_risk in ("MED", "HIGH"):
            risk_flags.append(f"FraudSentinel: {fraud_risk}")
        if concentration_warning:
            risk_flags.append("Buyer concentration > 40% — dependency risk")

        missing_docs: list[str] = []
        for r in top_recs:
            for d in r.get("required_docs", []):
                if d not in missing_docs:
                    missing_docs.append(d)

        summary_lines = [
            f"MSME: {slug.title()}, runway {runway}d, confidence {confidence}%.",
            f"Evidence integrity {integrity}/100; fraud risk {fraud_risk}.",
            f"Total overdue receivables: ₹{overdue/1e5:.1f}L.",
            f"Recommended product: {product}.",
            f"Decision posture: {self.payload['rescue'].get('decision', 'monitor').upper()}.",
        ]

        if top_recs:
            amount = float(top_recs[0].get("eligible_amount", 0.0))
            sanction = (
                f"Sanction {product} for MSME '{slug}' up to ₹{amount/1e5:.1f} Lakh, "
                f"tenor {top_recs[0].get('tenor_months', 12)} months, subject to standard KYC "
                f"and documented required documents. Rationale: {'; '.join(top_recs[0].get('reason_chain', []))}."
            )
            recommended_action = f"{self.payload['rescue'].get('decision', 'monitor').title()} — {product}"
        else:
            sanction = "No action required; continue portfolio monitoring."
            recommended_action = "Monitor"

        return {
            "msme_explanation_hi": msme_hi,
            "rm_brief": {
                "summary_5_lines": summary_lines,
                "risk_flags": risk_flags,
                "missing_docs": missing_docs,
                "recommended_action": recommended_action,
                "sanction_paragraph": sanction,
            },
            "source": "template",
        }


def _load_cache() -> dict[str, Any]:
    if not CACHE_PATH.exists():
        return {}
    try:
        with open(CACHE_PATH) as f:
            return json.load(f)
    except Exception:
        return {}


def _write_cache(cache: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(exist_ok=True)
    with open(CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=2)
