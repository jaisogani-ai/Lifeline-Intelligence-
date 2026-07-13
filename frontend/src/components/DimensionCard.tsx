import { useState } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronDown } from "lucide-react";
import type { DimensionScore } from "../api/types";
import { dimensionLabel, statusClass } from "../lib/colors";

const COLORS = { green: "#059669", amber: "#D97706", red: "#B91C1C" };

interface Props {
  name: string;
  dim: DimensionScore;
  drivers?: Array<{ human?: string; feature: string; impact: number; direction: string }>;
}

export function DimensionCard({ name, dim, drivers = [] }: Props) {
  const [open, setOpen] = useState(false);
  const label = dimensionLabel(name);
  const color = COLORS[dim.status];
  const trendData = (dim.trend ?? []).map((v, i) => ({ i, v: (v + 1) * 50 }));
  const relevantDrivers = drivers.filter((d) => d.feature !== "shap_error" && d.feature !== "insufficient_signal").slice(0, 3);

  return (
    <motion.button
      layout
      onClick={() => setOpen((v) => !v)}
      className="card card-hover text-left w-full block"
      whileHover={{ y: -2 }}
    >
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="text-xs uppercase tracking-wider text-slate-500 font-medium">
            {label}
          </div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-3xl font-semibold num" style={{ color }}>
              {dim.score}
            </span>
            <span className={statusClass(dim.status)}>{dim.status}</span>
          </div>
        </div>
        <ChevronDown
          className={`w-4 h-4 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </div>
      {trendData.length > 0 && (
        <div className="h-10 -mx-2">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trendData}>
              <defs>
                <linearGradient id={`grad-${name}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={color} stopOpacity={0.4} />
                  <stop offset="100%" stopColor={color} stopOpacity={0} />
                </linearGradient>
              </defs>
              <Area
                type="monotone"
                dataKey="v"
                stroke={color}
                strokeWidth={2}
                fill={`url(#grad-${name})`}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
      <div className="mt-2 text-xs text-slate-500 leading-relaxed line-clamp-2">
        {dim.explanation}
      </div>
      <AnimatePresence initial={false}>
        {open && relevantDrivers.length > 0 && (
          <motion.div
            key="drivers"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="pt-3 mt-3 border-t border-slate-100 space-y-1.5">
              <div className="text-[10px] uppercase tracking-wider text-slate-400 font-medium">
                Top model drivers
              </div>
              {relevantDrivers.map((d) => (
                <div key={d.feature} className="flex items-center justify-between text-xs">
                  <span className="text-slate-600">
                    {d.human ?? d.feature}
                  </span>
                  <span
                    className={`font-medium ${
                      d.direction === "increase_stress" ? "text-red-600" : "text-emerald-600"
                    }`}
                  >
                    {d.direction === "increase_stress" ? "↑" : "↓"} {Math.abs(d.impact).toFixed(3)}
                  </span>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.button>
  );
}
