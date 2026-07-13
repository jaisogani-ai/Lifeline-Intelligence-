import { motion, useMotionValue, useTransform, animate } from "framer-motion";
import { useEffect } from "react";

interface Props {
  score: number;
  status: "green" | "amber" | "red";
  label?: string;
}

const COLORS = {
  green: "#059669",
  amber: "#D97706",
  red: "#B91C1C",
};

const CIRC = 2 * Math.PI * 88;

export function HealthGauge({ score, status, label = "Financial Health" }: Props) {
  const color = COLORS[status];
  const clampedScore = Math.max(0, Math.min(100, score));

  const progress = useMotionValue(0);
  const dashOffset = useTransform(progress, (v) => CIRC - (CIRC * v) / 100);
  const displayScore = useTransform(progress, (v) => Math.round(v));

  useEffect(() => {
    const controls = animate(progress, clampedScore, { duration: 1.4, ease: "easeOut" });
    return controls.stop;
  }, [clampedScore, progress]);

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-56 h-56">
        <svg width="224" height="224" viewBox="0 0 224 224" className="-rotate-90">
          <circle
            cx="112"
            cy="112"
            r="88"
            stroke="#F1F5F9"
            strokeWidth="14"
            fill="none"
          />
          <motion.circle
            cx="112"
            cy="112"
            r="88"
            stroke={color}
            strokeWidth="14"
            fill="none"
            strokeDasharray={CIRC}
            style={{ strokeDashoffset: dashOffset }}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <motion.div className="display text-[52px] text-idbi-navy leading-none">
            {displayScore}
          </motion.div>
          <div className="micro mt-1.5">{label}</div>
        </div>
      </div>
    </div>
  );
}
