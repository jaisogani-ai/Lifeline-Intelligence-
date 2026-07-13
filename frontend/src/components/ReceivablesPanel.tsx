import { useState } from "react";
import { AlertTriangle, IndianRupee } from "lucide-react";
import type { BuyerGraphResult } from "../api/types";
import { formatINR, formatINRExact, interest43bh } from "../lib/format";
import { statusClass } from "../lib/colors";

interface Props {
  data?: BuyerGraphResult;
}

const BANK_RATE = 0.06; // RBI bank rate → 3× = 18% p.a., monthly rests

export function ReceivablesPanel({ data }: Props) {
  const [amount, setAmount] = useState<number>(1000000);
  const [daysOverdue, setDaysOverdue] = useState<number>(105);

  if (!data) return null;

  const interest43B = interest43bh(amount, daysOverdue, BANK_RATE);

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <IndianRupee className="w-5 h-5 text-idbi-navy" />
          <div className="font-semibold text-idbi-navy">Receivables</div>
        </div>
        {data.concentration_warning && (
          <div className="pill-amber">
            <AlertTriangle className="w-3.5 h-3.5" />
            Buyer concentration risk
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 mb-4">
        <StatTile label="Total receivables" value={formatINR(data.total_receivables)} />
        <StatTile
          label="Stuck beyond due date"
          value={formatINR(data.total_overdue)}
          accent="text-red-600"
        />
      </div>

      <div className="space-y-2">
        {data.buyers.slice(0, 5).map((b) => (
          <div
            key={b.name}
            className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2.5"
          >
            <div>
              <div className="font-medium text-sm text-idbi-navy">{b.name}</div>
              <div className="text-[11px] text-slate-500">
                {formatINR(b.receivables_outstanding)} outstanding · {(b.concentration * 100).toFixed(0)}% share
              </div>
            </div>
            <div className={statusClass(b.status)}>
              {b.pays_early ? "Early payer" : `${b.avg_delay_days}d avg delay`}
            </div>
          </div>
        ))}
      </div>

      <div className="mt-5 pt-4 border-t border-slate-100">
        <div className="text-xs uppercase tracking-wider text-slate-500 font-medium mb-2">
          Section 43B(h) interest calculator
        </div>
        <div className="grid grid-cols-2 gap-3">
          <label className="text-xs text-slate-500">
            Invoice amount (₹)
            <input
              type="number"
              value={amount}
              onChange={(e) => setAmount(Number(e.target.value) || 0)}
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm num focus:outline-none focus:border-idbi-navy"
            />
          </label>
          <label className="text-xs text-slate-500">
            Days overdue
            <input
              type="number"
              value={daysOverdue}
              onChange={(e) => setDaysOverdue(Number(e.target.value) || 0)}
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm num focus:outline-none focus:border-idbi-navy"
            />
          </label>
        </div>
        <div className="mt-3 rounded-xl bg-idbi-navy text-white p-3 flex items-center justify-between">
          <span className="text-xs uppercase tracking-wider opacity-80">Interest owed (43B(h))</span>
          <span className="text-lg font-semibold num">{formatINRExact(interest43B)}</span>
        </div>
        <div className="text-[10px] text-slate-400 mt-1.5">
          3× RBI bank rate, compounded monthly (MSMED Act S.16) — accrues past the 45-day appointed day.
        </div>
      </div>
    </div>
  );
}

function StatTile({ label, value, accent = "text-idbi-navy" }: { label: string; value: string; accent?: string }) {
  return (
    <div className="rounded-xl bg-slate-50 px-3 py-2.5">
      <div className="text-[11px] uppercase tracking-wider text-slate-500 font-medium">
        {label}
      </div>
      <div className={`text-lg font-semibold num mt-0.5 ${accent}`}>{value}</div>
    </div>
  );
}
