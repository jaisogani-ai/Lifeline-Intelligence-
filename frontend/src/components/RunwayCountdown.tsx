import { motion, useMotionValue, useTransform, animate } from "framer-motion";
import { useEffect } from "react";
import { runwayBand } from "../lib/colors";

interface Props {
  days: number;
  label?: string;
  boostFrom?: number | null;
}

export function RunwayCountdown({ days, label = "Cash Runway", boostFrom }: Props) {
  const band = runwayBand(days);
  const displayValue = useMotionValue(boostFrom ?? Math.max(0, days - 25));
  const displayNumber = useTransform(displayValue, (v) => Math.round(v));

  useEffect(() => {
    const start = boostFrom ?? Math.max(0, days - 25);
    displayValue.set(start);
    const controls = animate(displayValue, days, { duration: 1.8, ease: "easeOut" });
    return controls.stop;
  }, [days, boostFrom, displayValue]);

  const pulse = days < 30 ? "animate-pulseRed" : "";

  return (
    <div className="flex-1">
      <div className={`card ${pulse}`}>
        <div className="flex items-center justify-between mb-3">
          <div className="micro">{label}</div>
          <div className={`text-xs font-semibold ${band.color}`}>{band.label}</div>
        </div>
        <div className="flex items-baseline gap-3">
          <motion.div
            className="display text-[76px] leading-none"
            style={{ color: band.hex }}
          >
            {displayNumber}
          </motion.div>
          <div className="text-2xl text-idbi-muted">days</div>
        </div>
        <div className="mt-4 h-2 rounded-full bg-slate-100 overflow-hidden">
          <motion.div
            className="h-full rounded-full"
            style={{ backgroundColor: band.hex }}
            initial={{ width: 0 }}
            animate={{ width: `${Math.min(100, (days / 180) * 100)}%` }}
            transition={{ duration: 1.4, ease: "easeOut" }}
          />
        </div>
        <div className="mt-2 flex justify-between text-[10px] text-slate-400 uppercase tracking-wider">
          <span>0d</span>
          <span>30d</span>
          <span>90d</span>
          <span>180d+</span>
        </div>
      </div>
    </div>
  );
}
