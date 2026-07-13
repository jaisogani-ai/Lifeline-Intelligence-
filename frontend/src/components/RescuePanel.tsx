import { useState } from "react";
import { motion } from "framer-motion";
import { CheckCircle2, FileText, ShieldAlert } from "lucide-react";
import type { ExplanationResult, RescueResult } from "../api/types";
import { formatINR } from "../lib/format";

interface Props {
  rescue?: RescueResult;
  explanation?: ExplanationResult;
  onApprove?: (product: string) => Promise<void> | void;
  highlightedProduct?: string | null;
}

export function RescuePanel({ rescue, explanation, onApprove, highlightedProduct }: Props) {
  const [approving, setApproving] = useState<string | null>(null);
  const [approved, setApproved] = useState<string | null>(null);

  if (!rescue) return null;

  const handle = async (product: string) => {
    setApproving(product);
    try {
      await onApprove?.(product);
      setApproved(product);
    } finally {
      setApproving(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-idbi-navy" />
            <div className="font-semibold text-idbi-navy">Rescue actions</div>
          </div>
          <span
            className={
              rescue.decision === "approve"
                ? "pill-green"
                : rescue.decision === "decline"
                ? "pill-red"
                : "pill-amber"
            }
          >
            {rescue.decision.toUpperCase()}
          </span>
        </div>
        <div className="space-y-3">
          {rescue.recommendations.map((rec) => {
            const isDecline = rec.product.toLowerCase().includes("decline");
            const isHighlight = highlightedProduct && rec.product === highlightedProduct;
            return (
              <motion.div
                key={rec.product}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className={`rounded-2xl border p-4 ${
                  isDecline
                    ? "border-red-200 bg-red-50/40"
                    : isHighlight
                    ? "border-idbi-navy bg-idbi-navy/5 ring-2 ring-idbi-navy/30"
                    : "border-slate-200"
                }`}
              >
                <div className="flex items-start justify-between gap-4 mb-2">
                  <div>
                    <div className="font-semibold text-idbi-navy">{rec.product}</div>
                    <div className="text-xs text-slate-500 mt-0.5">{rec.action}</div>
                  </div>
                  {rec.eligible_amount > 0 && (
                    <div className="text-right shrink-0">
                      <div className="text-[10px] uppercase tracking-wider text-slate-400">
                        Eligible
                      </div>
                      <div className="text-lg font-semibold num text-idbi-navy">
                        {formatINR(rec.eligible_amount)}
                      </div>
                      {rec.tenor_months > 0 && (
                        <div className="text-[10px] text-slate-500">tenor {rec.tenor_months}mo</div>
                      )}
                    </div>
                  )}
                </div>
                <ul className="text-xs text-slate-600 space-y-1 mb-3">
                  {rec.reason_chain.map((r, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="text-slate-400">·</span>
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
                {rec.required_docs.length > 0 && (
                  <div className="mb-3">
                    <div className="text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                      Required documents
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {rec.required_docs.map((d) => (
                        <span
                          key={d}
                          className="text-[11px] rounded-full bg-slate-100 text-slate-600 px-2 py-0.5"
                        >
                          {d}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {!isDecline && onApprove && (
                  <button
                    onClick={() => handle(rec.product)}
                    disabled={approving === rec.product || approved === rec.product}
                    className="btn-primary w-full"
                  >
                    {approved === rec.product ? (
                      <>
                        <CheckCircle2 className="w-4 h-4" />
                        Approved
                      </>
                    ) : approving === rec.product ? (
                      "Approving…"
                    ) : (
                      "Approve & simulate"
                    )}
                  </button>
                )}
              </motion.div>
            );
          })}
        </div>
      </div>
      {explanation && (
        <div className="card">
          <div className="flex items-center gap-2 mb-3">
            <FileText className="w-5 h-5 text-idbi-navy" />
            <div className="font-semibold text-idbi-navy">RM brief</div>
            <span className="pill-navy ml-auto">{explanation.source}</span>
          </div>
          <div className="space-y-2 text-sm">
            {explanation.rm_brief.summary_5_lines.map((l, i) => (
              <div key={i} className="text-slate-700">{l}</div>
            ))}
          </div>
          {explanation.rm_brief.risk_flags.length > 0 && (
            <div className="mt-4">
              <div className="text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                Risk flags
              </div>
              <ul className="text-xs text-red-600 space-y-1">
                {explanation.rm_brief.risk_flags.map((f, i) => (
                  <li key={i}>· {f}</li>
                ))}
              </ul>
            </div>
          )}
          <div className="mt-4 rounded-xl bg-slate-50 p-3 text-xs italic text-slate-600">
            {explanation.rm_brief.sanction_paragraph}
          </div>
        </div>
      )}
      {explanation && (
        <div className="card bg-gradient-to-br from-emerald-50 to-white">
          <div className="text-[10px] uppercase tracking-wider text-emerald-700 font-medium mb-1">
            MSME-facing message (Hinglish)
          </div>
          <div className="text-sm text-slate-700 leading-relaxed">
            {explanation.msme_explanation_hi}
          </div>
        </div>
      )}
    </div>
  );
}
