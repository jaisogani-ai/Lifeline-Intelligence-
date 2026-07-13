import { motion, AnimatePresence } from "framer-motion";
import { X } from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, XAxis, YAxis } from "recharts";
import type { PortfolioRow } from "../api/types";
import { useMsmeBundle } from "../hooks/useMsmeData";
import { HealthGauge } from "./HealthGauge";
import { RunwayCountdown } from "./RunwayCountdown";
import { humanFeature } from "../lib/format";

interface Props {
  row: PortfolioRow | null;
  onClose: () => void;
}

export function DetailDrawer({ row, onClose }: Props) {
  const bundle = useMsmeBundle(row?.id ?? null, row?.slug ?? null);

  return (
    <AnimatePresence>
      {row && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-900/30 z-40"
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 30, stiffness: 260 }}
            className="fixed top-0 right-0 h-full w-full max-w-[560px] bg-slate-50 z-50 overflow-y-auto"
          >
            <div className="sticky top-0 bg-white border-b border-slate-100 px-5 py-4 flex items-center justify-between">
              <div>
                <div className="font-semibold text-idbi-navy">{row.legal_name}</div>
                <div className="text-[11px] text-slate-500">{row.sector} · {row.location}</div>
              </div>
              <button onClick={onClose} className="p-1.5 hover:bg-slate-100 rounded-lg">
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            <div className="p-5 space-y-4">
              {bundle.healthcard ? (
                <>
                  <div className="card flex gap-4 items-center">
                    {bundle.healthcard.integrity_withheld || bundle.healthcard.overall_score === null ? (
                      <div className="min-w-[224px] flex flex-col items-center text-center py-4">
                        <span className="pill-red mb-2">Integrity failure</span>
                        <div className="text-xs text-slate-500 max-w-[200px]">
                          {bundle.healthcard.withheld_reason ?? "Health score withheld"}
                        </div>
                      </div>
                    ) : (
                      <HealthGauge
                        score={bundle.healthcard.overall_score ?? 0}
                        status={bundle.healthcard.overall_status as any}
                      />
                    )}
                    <div className="flex-1">
                      <div className="text-[10px] uppercase tracking-wider text-slate-500 font-medium">
                        Confidence
                      </div>
                      <div className="w-full h-3 rounded-full bg-slate-100 mt-1 overflow-hidden">
                        <div
                          className="h-full bg-idbi-navy"
                          style={{ width: `${bundle.healthcard.confidence}%` }}
                        />
                      </div>
                      <div className="text-sm text-idbi-navy num font-medium mt-1">
                        {bundle.healthcard.confidence}%
                      </div>
                    </div>
                  </div>
                  <RunwayCountdown days={bundle.healthcard.cash_runway_days} />
                  <ShapChart drivers={bundle.healthcard.top_drivers} />
                </>
              ) : (
                <div className="text-sm text-slate-500">Loading…</div>
              )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

function ShapChart({ drivers }: { drivers: Array<{ human?: string; feature: string; impact: number; direction: string }> }) {
  const data = drivers
    .filter((d) => d.feature !== "shap_error" && d.feature !== "insufficient_signal")
    .map((d) => ({
      name: d.human ?? humanFeature(d.feature),
      value: d.direction === "increase_stress" ? Math.abs(d.impact) : -Math.abs(d.impact),
    }));
  if (data.length === 0) return null;
  return (
    <div className="card">
      <div className="text-[10px] uppercase tracking-wider text-slate-500 font-medium mb-3">
        SHAP driver contribution
      </div>
      <div className="h-52">
        <ResponsiveContainer>
          <BarChart data={data} layout="vertical" margin={{ left: 12, right: 20 }}>
            <XAxis type="number" hide />
            <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11, fill: "#64748B" }} />
            <Bar dataKey="value" radius={[0, 6, 6, 0]}>
              {data.map((d, i) => (
                <Cell key={i} fill={d.value >= 0 ? "#B91C1C" : "#059669"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
        <span>← reduces stress</span>
        <span>increases stress →</span>
      </div>
    </div>
  );
}
