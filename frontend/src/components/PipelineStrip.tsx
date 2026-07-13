import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Check, Clock } from "lucide-react";

const AGENTS = [
  { key: "consent", label: "Consent" },
  { key: "ingestion", label: "Ingest" },
  { key: "evidence", label: "Evidence" },
  { key: "fraud_sentinel", label: "Fraud" },
  { key: "survival", label: "Survival" },
  { key: "buyer_graph", label: "Buyers" },
  { key: "rescue", label: "Rescue" },
  { key: "explainer", label: "Explain" },
];

interface Props {
  running?: boolean;
  completedSteps?: string[];
  compact?: boolean;
}

export function PipelineStrip({ running = false, completedSteps = [], compact = false }: Props) {
  const [phase, setPhase] = useState(completedSteps.length);

  useEffect(() => {
    if (!running) {
      setPhase(AGENTS.length);
      return;
    }
    setPhase(0);
    const interval = setInterval(() => {
      setPhase((p) => (p >= AGENTS.length ? AGENTS.length : p + 1));
    }, 250);
    return () => clearInterval(interval);
  }, [running]);

  return (
    <div className={`flex items-center gap-2 ${compact ? "text-[10px]" : "text-xs"}`}>
      {AGENTS.map((agent, i) => {
        const done = i < phase;
        const active = i === phase && running;
        return (
          <motion.div
            key={agent.key}
            className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 border transition-colors ${
              done
                ? "bg-emerald-50 border-emerald-200 text-emerald-700"
                : active
                ? "bg-idbi-navy text-white border-idbi-navy"
                : "bg-slate-50 border-slate-100 text-slate-400"
            }`}
            initial={{ opacity: 0.4 }}
            animate={{ opacity: done || active ? 1 : 0.5 }}
          >
            {done ? (
              <Check className="w-3 h-3" />
            ) : active ? (
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ repeat: Infinity, duration: 1, ease: "linear" }}
              >
                <Clock className="w-3 h-3" />
              </motion.div>
            ) : (
              <div className="w-2 h-2 rounded-full bg-slate-300" />
            )}
            <span className="font-medium">{agent.label}</span>
          </motion.div>
        );
      })}
    </div>
  );
}
