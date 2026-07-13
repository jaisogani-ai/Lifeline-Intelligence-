import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { AlertOctagon, ArrowRight, PhoneCall, TrendingUp } from "lucide-react";
import { api } from "../api/client";
import type { ActionQueueEntry, PortfolioRow } from "../api/types";
import { formatLakh } from "../lib/format";

interface Props {
  rows: PortfolioRow[];
  onOpen?: (row: PortfolioRow) => void;
}

export function ActionQueue({ rows, onOpen }: Props) {
  const [queue, setQueue] = useState<ActionQueueEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .actionQueue()
      .then((r) => setQueue(r.queue))
      .finally(() => setLoading(false));
  }, [rows]);

  const totalOpportunity = queue.reduce((s, q) => s + q.revenue_opportunity_inr, 0);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2">
            <PhoneCall className="w-5 h-5 text-idbi-navy" />
            <div className="font-semibold text-idbi-navy">RM Action Queue</div>
          </div>
          <div className="text-xs text-slate-500 mt-0.5">
            Who to call first today — ranked by intervention priority.
          </div>
        </div>
        <div className="text-right">
          <div className="text-[10px] uppercase tracking-wider text-slate-400">
            Book opportunity
          </div>
          <div className="text-lg font-semibold num text-emerald-600">
            {formatLakh(totalOpportunity / 1e5)}
          </div>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[0, 1, 2, 3, 4].map((i) => (
            <div key={i} className="h-20 bg-white rounded-2xl shadow-card animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {queue.map((entry, i) => {
            const isRisk = entry.lane === "risk";
            const row = rows.find((r) => r.id === entry.msme_id);
            return (
              <motion.button
                key={entry.msme_id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
                onClick={() => row && onOpen?.(row)}
                className={`w-full text-left card card-hover flex items-center gap-4 ${
                  isRisk ? "border-red-200 bg-red-50/40 animate-pulseRed" : ""
                }`}
              >
                <div
                  className={`w-10 h-10 rounded-md grid place-items-center display text-xl shrink-0 ${
                    isRisk ? "text-white" : "text-white"
                  }`}
                  style={{ background: isRisk ? "#B91C1C" : "#1E3A8A" }}
                >
                  {entry.rank}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-idbi-navy">{entry.legal_name}</span>
                    {isRisk ? (
                      <span className="pill-red">
                        <AlertOctagon className="w-3 h-3" /> Risk
                      </span>
                    ) : (
                      <span className="pill-navy">{entry.borrower_profile}</span>
                    )}
                  </div>
                  <div className="text-xs text-slate-600 mt-1 truncate">{entry.why}</div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-[10px] uppercase tracking-wider text-slate-400">
                    {isRisk ? "Action" : "Opportunity"}
                  </div>
                  <div className={`text-sm font-semibold num ${isRisk ? "text-red-600" : "text-emerald-600"}`}>
                    {isRisk ? "Freeze / EDD" : formatLakh(entry.revenue_opportunity_inr / 1e5)}
                  </div>
                  <div className="text-[11px] text-slate-500 flex items-center gap-1 justify-end mt-0.5">
                    {entry.recommended_action}
                    <ArrowRight className="w-3 h-3" />
                  </div>
                </div>
                <div className="w-14 text-center shrink-0">
                  <div className="text-[10px] uppercase tracking-wider text-slate-400">Priority</div>
                  <div className="text-lg font-semibold num text-idbi-navy flex items-center justify-center gap-0.5">
                    {entry.priority_score}
                    {!isRisk && entry.priority_score >= 60 && (
                      <TrendingUp className="w-3 h-3 text-amber-500" />
                    )}
                  </div>
                </div>
              </motion.button>
            );
          })}
        </div>
      )}
    </div>
  );
}
