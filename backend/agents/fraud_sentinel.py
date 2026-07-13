"""FraudSentinelAgent — graph-based fraud detection on transaction flows."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

import numpy as np
import networkx as nx
from sklearn.ensemble import IsolationForest

from ..models import MSME, Transaction
from .base import BaseAgent

CYCLE_LENGTH_BOUND = 4
CYCLE_DATE_WINDOW_DAYS = 30
CYCLE_AMOUNT_TOLERANCE = 0.20
ROUND_NUMBER_THRESHOLD = 0.35
BURST_CONTAMINATION = 0.15


class FraudSentinelAgent(BaseAgent):
    """Directed-graph cycle detection + inflow burst + round-number clustering."""

    name = "fraud_sentinel"

    def analyze(self, msme_id: int) -> dict[str, Any]:
        msme: MSME | None = self.db.get(MSME, msme_id)
        if msme is None:
            raise ValueError(f"MSME id={msme_id} not found")

        txns = (
            self.db.query(Transaction)
            .filter(Transaction.msme_id == msme_id)
            .order_by(Transaction.date.asc())
            .all()
        )

        cycles = self._detect_cycles(txns)
        burst_months = self._detect_bursts(txns)
        round_ratio, round_flag = self._round_number_ratio(txns)
        graph_payload = self._graph_payload(txns, cycles)

        risk_signals = 0
        evidence: list[dict[str, Any]] = []
        if cycles:
            risk_signals += 2
            evidence.append(
                {
                    "code": "CIRCULAR_UPI_RING",
                    "severity": "critical",
                    "message": f"Detected {len(cycles)} circular transaction ring(s) among related counterparties",
                    "cycles": cycles,
                }
            )
        if burst_months:
            risk_signals += 1
            evidence.append(
                {
                    "code": "INFLOW_BURST",
                    "severity": "high",
                    "message": f"Anomalous inflow burst in months: {', '.join(burst_months)}",
                    "months": burst_months,
                }
            )
        if round_flag:
            risk_signals += 1
            evidence.append(
                {
                    "code": "ROUND_NUMBER_CLUSTERING",
                    "severity": "medium",
                    "message": f"{int(round_ratio*100)}% of transactions are round-number amounts",
                    "ratio": round_ratio,
                }
            )

        if risk_signals >= 3:
            fraud_risk = "HIGH"
        elif risk_signals == 2:
            fraud_risk = "MED"
        elif risk_signals == 1:
            fraud_risk = "MED" if cycles else "LOW"
        else:
            fraud_risk = "LOW"

        return {
            "fraud_risk": fraud_risk,
            "cycles": cycles,
            "burst_months": burst_months,
            "round_number_ratio": round(float(round_ratio), 3),
            "evidence": evidence,
            "graph": graph_payload,
        }

    # ------------------------------------------------------------------
    # Detection primitives
    # ------------------------------------------------------------------

    def _detect_cycles(self, txns: list[Transaction]) -> list[list[str]]:
        """Detect short directed cycles that look like circular UPI self-transfers.

        Because every counterparty transacts *through* the MSME's account, we
        build a **money-flow** graph: an edge X → Y exists if we observe a
        credit from X followed by a debit to Y on the same or next day, with
        matching amounts. That collapses the bipartite MSME↔counterparty
        pattern into a direct counterparty→counterparty graph, exposing rings
        like A→B→C→D→A.

        We index credits and debits by day for an O(N) sweep instead of O(N²).
        """
        graph = nx.DiGraph()
        edge_meta: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

        FLOW_WINDOW_DAYS = 2
        AMOUNT_TOLERANCE_FLOW = 0.15
        MATERIAL_MIN = 1_00_000

        credits_by_day: dict[date, list[Transaction]] = defaultdict(list)
        debits_by_day: dict[date, list[Transaction]] = defaultdict(list)
        for t in txns:
            if float(t.amount) < MATERIAL_MIN:
                continue
            if t.direction == "credit":
                credits_by_day[t.date].append(t)
            else:
                debits_by_day[t.date].append(t)

        for credit_date, credits in credits_by_day.items():
            for credit in credits:
                for offset in range(FLOW_WINDOW_DAYS + 1):
                    debit_date = credit_date + __import__("datetime").timedelta(days=offset)
                    for debit in debits_by_day.get(debit_date, []):
                        c_amt = float(credit.amount)
                        d_amt = float(debit.amount)
                        if c_amt == 0:
                            continue
                        if abs(c_amt - d_amt) / c_amt > AMOUNT_TOLERANCE_FLOW:
                            continue
                        src = (credit.counterparty or "").strip()
                        dst = (debit.counterparty or "").strip()
                        if not src or not dst or src == dst:
                            continue
                        graph.add_edge(src, dst)
                        meta = edge_meta[(src, dst)]
                        if len(meta) < 6:
                            meta.append({"date": credit.date, "amount": c_amt})

        detected: list[list[str]] = []
        seen: set[tuple[str, ...]] = set()
        try:
            for cycle in nx.simple_cycles(graph, length_bound=CYCLE_LENGTH_BOUND):
                if len(cycle) < 3:
                    continue
                key = tuple(sorted(cycle))
                if key in seen:
                    continue
                if not self._cycle_is_cohesive(cycle, edge_meta):
                    continue
                seen.add(key)
                detected.append(cycle)
                if len(detected) >= 8:
                    break
        except (nx.NetworkXNotImplemented, nx.NetworkXNoCycle):
            pass
        return detected

    def _resolve_edge(self, t: Transaction) -> tuple[str | None, str | None]:
        cp = (t.counterparty or "").strip()
        if not cp:
            return None, None
        if t.direction == "credit":
            return cp, "MSME"
        return "MSME", cp

    def _cycle_is_cohesive(
        self,
        cycle: list[str],
        edge_meta: dict[tuple[str, str], list[dict[str, Any]]],
    ) -> bool:
        """Require that each edge in the cycle has activity within a shared window."""
        n = len(cycle)
        candidate_windows: list[list[dict[str, Any]]] = []
        for i in range(n):
            a, b = cycle[i], cycle[(i + 1) % n]
            entries = edge_meta.get((a, b), [])
            if not entries:
                return False
            candidate_windows.append(entries)

        for anchor in candidate_windows[0]:
            base_date: date = anchor["date"]
            base_amount = anchor["amount"]
            ok = True
            for edges in candidate_windows[1:]:
                match = False
                for e in edges:
                    if abs((e["date"] - base_date).days) > CYCLE_DATE_WINDOW_DAYS:
                        continue
                    if base_amount == 0:
                        continue
                    if abs(e["amount"] - base_amount) / base_amount > CYCLE_AMOUNT_TOLERANCE:
                        continue
                    match = True
                    break
                if not match:
                    ok = False
                    break
            if ok:
                return True
        return False

    def _detect_bursts(self, txns: list[Transaction]) -> list[str]:
        credits_by_month: dict[str, float] = defaultdict(float)
        for t in txns:
            if t.direction == "credit":
                key = t.date.strftime("%Y-%m")
                credits_by_month[key] += float(t.amount)
        if len(credits_by_month) < 6:
            return []
        months = sorted(credits_by_month.keys())
        values = np.array([credits_by_month[m] for m in months]).reshape(-1, 1)
        try:
            model = IsolationForest(
                n_estimators=100,
                contamination=BURST_CONTAMINATION,
                random_state=42,
            )
            preds = model.fit_predict(values)
        except Exception:
            return []
        median = float(np.median(values))
        bursts: list[str] = []
        for month, val, pred in zip(months, values.flatten(), preds):
            if pred == -1 and val > median * 1.5:
                bursts.append(month)
        return bursts

    def _round_number_ratio(self, txns: list[Transaction]) -> tuple[float, bool]:
        if not txns:
            return 0.0, False
        material = [t for t in txns if float(t.amount) >= 1_00_000]
        if not material:
            return 0.0, False
        round_hits = sum(1 for t in material if int(float(t.amount)) % 10_000 == 0)
        ratio = round_hits / len(material)
        return ratio, ratio >= ROUND_NUMBER_THRESHOLD

    # ------------------------------------------------------------------
    # Graph payload for the frontend force-graph
    # ------------------------------------------------------------------

    def _graph_payload(
        self,
        txns: list[Transaction],
        cycles: list[list[str]],
    ) -> dict[str, Any]:
        import math

        node_stats: dict[str, dict[str, float]] = defaultdict(lambda: {"credit": 0.0, "debit": 0.0})
        edge_stats: dict[tuple[str, str], dict[str, Any]] = defaultdict(
            lambda: {"amount": 0.0, "count": 0, "first_ts": None, "last_ts": None}
        )
        for t in txns:
            src, dst = self._resolve_edge(t)
            if src is None or dst is None:
                continue
            node_stats[src]["credit" if t.direction == "credit" else "debit"] += float(t.amount)
            node_stats[dst]["credit" if t.direction == "credit" else "debit"] += float(t.amount)
            meta = edge_stats[(src, dst)]
            meta["amount"] += float(t.amount)
            meta["count"] += 1
            iso = t.date.isoformat()
            meta["first_ts"] = iso if meta["first_ts"] is None else min(meta["first_ts"], iso)
            meta["last_ts"] = iso if meta["last_ts"] is None else max(meta["last_ts"], iso)

        cycle_nodes: list[str] = []
        cycle_node_set: set[str] = set()
        cycle_edges: set[tuple[str, str]] = set()
        for cyc in cycles:
            n = len(cyc)
            for i in range(n):
                if cyc[i] not in cycle_node_set:
                    cycle_node_set.add(cyc[i])
                    cycle_nodes.append(cyc[i])
                cycle_edges.add((cyc[i], cyc[(i + 1) % n]))

        # Layout hints: MSME at centre, fraud-ring nodes locked on an inner ring,
        # everything else free to orbit outside. Coordinates are in an abstract
        # unit space the frontend scales; ``fx``/``fy`` lock a node in place.
        RING_RADIUS = 140
        ring_positions: dict[str, tuple[float, float]] = {}
        ring_count = max(1, len(cycle_nodes))
        for idx, name in enumerate(cycle_nodes):
            angle = (2 * math.pi * idx) / ring_count - math.pi / 2
            ring_positions[name] = (
                round(RING_RADIUS * math.cos(angle), 2),
                round(RING_RADIUS * math.sin(angle), 2),
            )

        nodes = []
        for name, stats in node_stats.items():
            node: dict[str, Any] = {
                "id": name,
                "type": "msme" if name == "MSME" else "counterparty",
                "credit": round(stats["credit"], 2),
                "debit": round(stats["debit"], 2),
                "in_cycle": name in cycle_node_set,
            }
            if name == "MSME":
                node["fx"] = 0.0
                node["fy"] = 0.0
                node["ring"] = "center"
            elif name in ring_positions:
                fx, fy = ring_positions[name]
                node["fx"] = fx
                node["fy"] = fy
                node["ring"] = "fraud"
            else:
                node["ring"] = "orbit"
            nodes.append(node)

        links = [
            {
                "source": src,
                "target": dst,
                "amount": round(meta["amount"], 2),
                "count": meta["count"],
                "in_cycle": (src, dst) in cycle_edges,
                "first_ts": meta["first_ts"],
                "last_ts": meta["last_ts"],
            }
            for (src, dst), meta in edge_stats.items()
        ]
        return {"nodes": nodes, "links": links, "cycles": cycles}
