import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  CheckCircle2,
  FileSearch,
  ShieldAlert,
  ShieldCheck,
  Users,
  Activity,
  ScrollText,
  HandCoins,
  MessageSquare,
} from "lucide-react";
import { api } from "../api/client";
import type { TranscriptEntry } from "../api/types";

interface Props {
  msmeId: number;
  slug: string;
}

const AGENT_META: Record<string, { label: string; icon: React.ReactNode }> = {
  consent: { label: "Consent", icon: <CheckCircle2 className="w-4 h-4" /> },
  ingestion: { label: "Ingestion", icon: <FileSearch className="w-4 h-4" /> },
  evidence: { label: "Evidence", icon: <ScrollText className="w-4 h-4" /> },
  fraud_sentinel: { label: "Fraud Sentinel", icon: <ShieldAlert className="w-4 h-4" /> },
  survival: { label: "Survival", icon: <Activity className="w-4 h-4" /> },
  buyer_graph: { label: "Buyer Graph", icon: <Users className="w-4 h-4" /> },
  rescue: { label: "Rescue", icon: <HandCoins className="w-4 h-4" /> },
  explainer: { label: "Explainer", icon: <MessageSquare className="w-4 h-4" /> },
};

const SEVERITY_STYLE: Record<string, string> = {
  info: "text-slate-400 bg-slate-100 border-slate-200",
  ok: "text-emerald-600 bg-emerald-50 border-emerald-200",
  warn: "text-amber-600 bg-amber-50 border-amber-200",
  critical: "text-red-600 bg-red-50 border-red-200",
};

export function AgentTranscript({ msmeId, slug }: Props) {
  const [entries, setEntries] = useState<TranscriptEntry[]>([]);

  useEffect(() => {
    api
      .transcript(msmeId, slug)
      .then((r) => setEntries(r.entries ?? []))
      .catch(() => setEntries([]));
  }, [msmeId, slug]);

  if (entries.length === 0) return null;

  return (
    <div className="card">
      <div className="flex items-center gap-2 mb-1">
        <ShieldCheck className="w-5 h-5 text-idbi-navy" />
        <div className="font-semibold text-idbi-navy">How 8 agents reached this decision</div>
      </div>
      <div className="text-xs text-slate-500 mb-4">
        Multi-agent debate trail — each specialist's verdict, in order.
      </div>
      <ol className="relative border-l border-slate-200 ml-4 space-y-3">
        {entries.map((e, i) => {
          const meta = AGENT_META[e.agent] ?? { label: e.agent, icon: <CheckCircle2 className="w-4 h-4" /> };
          const style = SEVERITY_STYLE[e.severity] ?? SEVERITY_STYLE.info;
          return (
            <motion.li
              key={e.agent}
              initial={{ opacity: 0, x: -6 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.06 }}
              className="ml-5"
            >
              <div className={`absolute -left-[9px] w-[18px] h-[18px] rounded-full grid place-items-center border ${style}`}>
                <div className="scale-[0.55]">{meta.icon}</div>
              </div>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="text-sm font-medium text-idbi-navy">{meta.label}</div>
                  <div className="text-xs text-slate-600 mt-0.5">{e.verdict}</div>
                </div>
                <div className="text-[10px] text-slate-400 num shrink-0">{e.duration_ms}ms</div>
              </div>
            </motion.li>
          );
        })}
      </ol>
    </div>
  );
}
