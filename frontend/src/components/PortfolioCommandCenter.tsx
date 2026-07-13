import { motion, useMotionValue, useTransform, animate } from "framer-motion";
import { useEffect } from "react";
import type { PortfolioSummary } from "../api/types";

interface Props {
  summary?: PortfolioSummary;
}

const DOT = {
  emerald: "#3B5BDB",
  red: "#B91C1C",
  amber: "#D97706",
  blue: "#3B5BDB",
};

export function PortfolioCommandCenter({ summary }: Props) {
  if (!summary) return null;
  return (
    <section
      className="rounded-card overflow-hidden"
      style={{ background: "#0A0F1E", boxShadow: "inset 0 1px 0 rgba(255,255,255,0.05)" }}
    >
      <div
        className="flex items-center justify-between px-6 py-3"
        style={{ borderBottom: "1px solid rgba(148,163,184,0.14)" }}
      >
        <span className="inline-flex items-center gap-2 text-[10px] uppercase tracking-[0.16em] text-idbi-faint">
          <span className="w-1.5 h-1.5 rounded-full" style={{ background: "#3B5BDB" }} />
          Simulated sandbox book
        </span>
        <span className="text-[10px] uppercase tracking-[0.12em]" style={{ color: "#64748B" }}>
          Portfolio snapshot · not IDBI production data
        </span>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4">
        <Stat
          label="Financeable receivables"
          value={summary.financeable_receivables_lakhs}
          currency
          dot={DOT.emerald}
          sub="TReDS / invoice discounting"
          divider
        />
        <Stat
          label="Fraud exposure blocked"
          value={summary.fraud_exposure_blocked_lakhs}
          currency
          dot={DOT.red}
          sub="withheld from lending"
          divider
        />
        <Stat
          label="Rescued before distress"
          value={summary.rescued_count}
          dot={DOT.emerald}
          sub="pre-distress interventions"
          divider
        />
        <Stat
          label="NTC borrowers onboarded"
          value={summary.ntc_onboarded_count}
          dot={DOT.amber}
          sub="thin-file · clean evidence"
        />
      </div>
    </section>
  );
}

function Stat({
  label,
  value,
  currency,
  dot,
  sub,
  divider = false,
}: {
  label: string;
  value: number;
  currency?: boolean;
  dot: string;
  sub: string;
  divider?: boolean;
}) {
  const raw = useMotionValue(0);
  const display = useTransform(raw, (v) =>
    currency ? `₹${(Math.round(v * 10) / 10).toFixed(1)}` : `${Math.round(v)}`,
  );

  useEffect(() => {
    raw.set(0);
    const c = animate(raw, value, { duration: 1.4, ease: [0.16, 1, 0.3, 1] });
    return c.stop;
  }, [value, raw]);

  return (
    <div
      className="px-6 pt-4 pb-5"
      style={divider ? { borderRight: "1px solid rgba(148,163,184,0.14)" } : undefined}
    >
      <div className="text-[11px] uppercase tracking-[0.12em] text-idbi-faint flex items-center gap-1.5 whitespace-nowrap">
        <span className="w-1.5 h-1.5 rounded-full flex-none" style={{ background: dot }} />
        {label}
      </div>
      <div className="display text-[40px] leading-[1.02] mt-2 flex items-baseline gap-1" style={{ color: "#F8FAFC" }}>
        <motion.span>{display}</motion.span>
        {currency && <span className="text-lg opacity-70">L</span>}
      </div>
      <div className="text-[11px] mt-1.5 text-idbi-faint whitespace-nowrap">{sub}</div>
    </div>
  );
}
