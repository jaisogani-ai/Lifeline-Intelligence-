import { useEffect, useMemo, useRef, useState } from "react";
import { Target, Loader2 } from "lucide-react";
import { api } from "../api/client";
import type { WhatIfResult } from "../api/types";
import { formatLakh } from "../lib/format";

interface Action {
  id: string;
  title: string;
}

// ids match the server-side WHATIF_ACTIONS map.
const ACTIONS: Action[] = [
  { id: "gst", title: "File next 3 GST returns on time" },
  { id: "buyers", title: "Push top-2 buyers to 45-day terms" },
  { id: "diversify", title: "Add 2 new buyers to lower concentration" },
  { id: "epfo", title: "Keep EPFO current for 3 months" },
  { id: "invoice", title: "Digitise invoicing (e-invoice)" },
];

interface Props {
  msmeId: number;
  currentRunway: number;
  currentScore: number;
  eligibleLoan: number;
}

export function GrowPathPanel({ msmeId, currentRunway, currentScore, eligibleLoan }: Props) {
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [sliderValue, setSliderValue] = useState(0);
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [computing, setComputing] = useState(false);
  const debounce = useRef<number | null>(null);

  const actions = useMemo(() => ACTIONS.filter((a) => checked[a.id]).map((a) => a.id), [checked]);

  // Server-side recompute (debounced) whenever the selection or slider changes.
  useEffect(() => {
    if (actions.length === 0 && sliderValue === 0) {
      setResult(null);
      return;
    }
    if (debounce.current) window.clearTimeout(debounce.current);
    setComputing(true);
    debounce.current = window.setTimeout(async () => {
      try {
        const r = await api.whatif(msmeId, actions, sliderValue);
        setResult(r);
      } finally {
        setComputing(false);
      }
    }, 260);
    return () => {
      if (debounce.current) window.clearTimeout(debounce.current);
    };
  }, [msmeId, actions, sliderValue]);

  const projScore = result?.overall_score ?? currentScore;
  const projRunway = result?.cash_runway_days ?? currentRunway;
  const projLoan = result?.eligible_ticket_inr ?? eligibleLoan;

  return (
    <div className="card">
      <div className="flex items-center gap-2 mb-4">
        <Target className="w-5 h-5 text-idbi-navy" />
        <div className="font-semibold text-idbi-navy">90-day Grow Path</div>
        {computing && <Loader2 className="w-4 h-4 text-slate-400 animate-spin ml-auto" />}
      </div>
      <div className="space-y-2">
        {ACTIONS.map((a) => (
          <label
            key={a.id}
            className="flex items-center gap-3 rounded-xl px-3 py-2 hover:bg-slate-50 transition-colors cursor-pointer"
          >
            <input
              type="checkbox"
              checked={!!checked[a.id]}
              onChange={(e) => setChecked((c) => ({ ...c, [a.id]: e.target.checked }))}
              className="accent-idbi-navy"
            />
            <div className="flex-1 text-sm">{a.title}</div>
          </label>
        ))}
      </div>
      <div className="mt-4 pt-4 border-t border-slate-100">
        <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
          <span>Additional what-if boost</span>
          <span>{sliderValue}%</span>
        </div>
        <input
          type="range"
          min="0"
          max="30"
          value={sliderValue}
          onChange={(e) => setSliderValue(Number(e.target.value))}
          className="w-full accent-idbi-navy"
        />
      </div>
      <div className="mt-4 grid grid-cols-3 gap-3">
        <ProjectedTile label="Projected score" value={projScore.toString()} delta={projScore - currentScore} />
        <ProjectedTile
          label="Projected runway"
          value={`${projRunway}d`}
          delta={projRunway - currentRunway}
        />
        <ProjectedTile label="Eligible ticket" value={formatLakh(projLoan / 1e5)} highlight />
      </div>
      <div className="text-[10px] text-slate-400 mt-2 text-center">
        Recomputed server-side by the Survival model — not a client estimate.
      </div>
    </div>
  );
}

function ProjectedTile({
  label,
  value,
  highlight = false,
  delta,
}: {
  label: string;
  value: string;
  highlight?: boolean;
  delta?: number;
}) {
  return (
    <div
      className={`rounded-xl px-3 py-2.5 text-center ${
        highlight ? "bg-idbi-navy text-white" : "bg-slate-50 text-idbi-navy"
      }`}
    >
      <div className="text-[10px] uppercase tracking-wider opacity-70">{label}</div>
      <div className="text-lg font-semibold num mt-0.5">{value}</div>
      {delta !== undefined && delta !== 0 && (
        <div className={`text-[10px] font-medium ${delta > 0 ? "text-emerald-500" : "text-red-400"}`}>
          {delta > 0 ? "+" : ""}
          {delta}
        </div>
      )}
    </div>
  );
}
