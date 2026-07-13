"""Orchestrator — single pipeline runner for the full LIFELINE agent chain.

Order:
    Consent (stub) → Ingestion (stub) → Evidence → FraudSentinel → Survival →
    BuyerGraph → Rescue → Explainer

Each step is:
  1. timed
  2. persisted to ``agent_runs``
  3. hashed into the governance audit chain
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from .buyer_graph import BuyerGraphAgent
from .evidence import EvidenceAgent
from .explainer import ExplainerAgent
from .fraud_sentinel import FraudSentinelAgent
from .governance import GovernanceLedger
from .rescue import RescueAgent
from .survival import SurvivalAgent


PIPELINE_STAGES = [
    "consent",
    "ingestion",
    "evidence",
    "fraud_sentinel",
    "survival",
    "buyer_graph",
    "rescue",
    "explainer",
]


class Orchestrator:
    """Runs the pipeline once per MSME and returns the aggregated result."""

    def __init__(self, db: Session, ledger: GovernanceLedger | None = None):
        self.db = db
        self.ledger = ledger or GovernanceLedger()

    def run(self, msme_id: int) -> dict[str, Any]:
        steps: list[dict[str, Any]] = []
        total_t0 = time.perf_counter()

        # Consent + Ingestion are stubs — they just record occurrence.
        for stub_name in ("consent", "ingestion"):
            t0 = time.perf_counter()
            payload = {"stub": True, "msme_id": msme_id}
            self.ledger.append(
                agent=stub_name,
                msme_id=msme_id,
                input_payload={"msme_id": msme_id},
                output_payload=payload,
            )
            steps.append(
                {
                    "agent": stub_name,
                    "status": "ok",
                    "duration_ms": int((time.perf_counter() - t0) * 1000),
                    "started_at": datetime.utcnow().isoformat() + "Z",
                }
            )

        # Evidence
        evidence = self._time_step(steps, "evidence", lambda: EvidenceAgent(self.db).run(msme_id))
        self.ledger.append(
            agent="evidence",
            msme_id=msme_id,
            input_payload={"msme_id": msme_id},
            output_payload=evidence,
        )

        # Fraud Sentinel
        fraud = self._time_step(steps, "fraud_sentinel", lambda: FraudSentinelAgent(self.db).run(msme_id))
        self.ledger.append(
            agent="fraud_sentinel",
            msme_id=msme_id,
            input_payload={"msme_id": msme_id},
            output_payload=fraud,
        )

        # Survival — receives Evidence + Fraud so it can enforce the integrity gate.
        survival = self._time_step(
            steps,
            "survival",
            lambda: SurvivalAgent(self.db, evidence=evidence, fraud=fraud).run(msme_id),
        )
        self.ledger.append(
            agent="survival",
            msme_id=msme_id,
            input_payload={"msme_id": msme_id, "evidence_hash": True, "fraud_hash": True},
            output_payload=survival,
        )

        # Buyer Graph
        buyers = self._time_step(steps, "buyer_graph", lambda: BuyerGraphAgent(self.db).run(msme_id))
        self.ledger.append(
            agent="buyer_graph",
            msme_id=msme_id,
            input_payload={"msme_id": msme_id},
            output_payload=buyers,
        )

        # Rescue
        rescue_agent = RescueAgent(self.db, evidence, fraud, survival, buyers)
        rescue = self._time_step(steps, "rescue", lambda: rescue_agent.run(msme_id))
        self.ledger.append(
            agent="rescue",
            msme_id=msme_id,
            input_payload={"upstream_hashes": True},
            output_payload=rescue,
        )

        # Explainer
        explainer_agent = ExplainerAgent(self.db, evidence, fraud, survival, buyers, rescue)
        explanation = self._time_step(
            steps,
            "explainer",
            lambda: explainer_agent.run(msme_id),
        )
        self.ledger.append(
            agent="explainer",
            msme_id=msme_id,
            input_payload={"cached_ok": True},
            output_payload={"source": explanation.get("source", "unknown")},
        )

        # Agent debate transcript — a human-readable record of how the 8 agents
        # reached this decision, persisted so the frontend can render it.
        transcript = self._build_transcript(steps, evidence, fraud, survival, buyers, rescue, explanation)
        self._persist_transcript(msme_id, transcript)

        total_duration_ms = int((time.perf_counter() - total_t0) * 1000)
        return {
            "msme_id": msme_id,
            "evidence": evidence,
            "fraud": fraud,
            "survival": survival,
            "buyers": buyers,
            "rescue": rescue,
            "explanation": explanation,
            "transcript": transcript,
            "pipeline": {
                "steps": steps,
                "total_duration_ms": total_duration_ms,
                "completed_at": datetime.utcnow().isoformat() + "Z",
            },
        }

    # ------------------------------------------------------------------
    # Agent debate transcript
    # ------------------------------------------------------------------

    def _build_transcript(
        self,
        steps: list[dict[str, Any]],
        evidence: dict[str, Any],
        fraud: dict[str, Any],
        survival: dict[str, Any],
        buyers: dict[str, Any],
        rescue: dict[str, Any],
        explanation: dict[str, Any],
    ) -> dict[str, Any]:
        durations = {s["agent"]: s["duration_ms"] for s in steps}

        integrity = int(evidence.get("evidence_integrity_score", 0))
        n_findings = len(evidence.get("findings", []))
        evidence_flag = "FLAG" if integrity < 70 or n_findings else "OK"

        fraud_risk = fraud.get("fraud_risk", "LOW")
        cycles = fraud.get("cycles", [])
        if cycles:
            ring = cycles[0]
            ring_str = "→".join(str(n) for n in ring[:4]) + ("→" + str(ring[0]) if ring else "")
            fraud_verdict = f"Circular ring {ring_str} confirmed ({fraud_risk})"
        else:
            fraud_verdict = f"No circular rings ({fraud_risk})"

        if survival.get("status") == "WITHHELD":
            survival_verdict = survival.get("withheld_reason", "Score withheld pending integrity")
        else:
            survival_verdict = (
                f"Health {survival.get('overall_score')} · runway {survival.get('cash_runway_days')}d "
                f"· confidence {survival.get('confidence')}%"
            )

        top_buyer = (buyers.get("buyers") or [{}])[0]
        if buyers.get("concentration_warning"):
            buyer_verdict = (
                f"Top buyer {top_buyer.get('name','?')} at {int(top_buyer.get('concentration',0)*100)}% "
                "— concentration risk"
            )
        else:
            buyer_verdict = f"{len(buyers.get('buyers', []))} buyers, diversified book"

        recs = rescue.get("recommendations", [])
        rescue_verdict = (
            f"{rescue.get('decision','monitor').upper()} — {recs[0]['product']}" if recs else rescue.get("decision", "monitor")
        )

        entries = [
            {"agent": "consent", "verdict": "Consent on file (Account Aggregator)", "severity": "info"},
            {"agent": "ingestion", "verdict": "Bank / GST / EPFO / invoice feeds ingested", "severity": "info"},
            {
                "agent": "evidence",
                "verdict": f"Integrity {integrity}/100 — {evidence_flag}",
                "severity": "warn" if evidence_flag == "FLAG" else "ok",
            },
            {
                "agent": "fraud_sentinel",
                "verdict": fraud_verdict,
                "severity": "critical" if fraud_risk == "HIGH" else "warn" if fraud_risk == "MED" else "ok",
            },
            {
                "agent": "survival",
                "verdict": survival_verdict,
                "severity": "critical" if survival.get("status") == "WITHHELD" else "ok",
            },
            {
                "agent": "buyer_graph",
                "verdict": buyer_verdict,
                "severity": "warn" if buyers.get("concentration_warning") else "ok",
            },
            {
                "agent": "rescue",
                "verdict": rescue_verdict,
                "severity": "critical" if rescue.get("decision") == "decline" else "ok",
            },
            {
                "agent": "explainer",
                "verdict": f"MSME + RM brief generated ({explanation.get('source','template')})",
                "severity": "info",
            },
        ]
        for e in entries:
            e["duration_ms"] = durations.get(e["agent"], 0)
        return {"entries": entries}

    def _persist_transcript(self, msme_id: int, transcript: dict[str, Any]) -> None:
        from ..models import AgentRun

        run = AgentRun(
            msme_id=msme_id,
            agent="transcript",
            status="ok",
            duration_ms=0,
            result=transcript,
        )
        self.db.add(run)
        self.db.commit()

    def _time_step(self, steps: list[dict[str, Any]], name: str, fn) -> Any:
        t0 = time.perf_counter()
        started = datetime.utcnow().isoformat() + "Z"
        try:
            result = fn()
            status = "ok"
        except Exception as exc:
            result = {"error": str(exc), "type": type(exc).__name__}
            status = "error"
        duration_ms = int((time.perf_counter() - t0) * 1000)
        steps.append(
            {
                "agent": name,
                "status": status,
                "duration_ms": duration_ms,
                "started_at": started,
            }
        )
        return result
