import { useEffect } from "react";
import { ShieldAlert, Layers } from "lucide-react";
import type { PortfolioRow } from "../api/types";
import { useMsmeBundle } from "../hooks/useMsmeData";
import { HealthGauge } from "../components/HealthGauge";
import { RunwayCountdown } from "../components/RunwayCountdown";
import { DimensionGrid } from "../components/DimensionGrid";
import { GrowPathPanel } from "../components/GrowPathPanel";
import { ReceivablesPanel } from "../components/ReceivablesPanel";
import { PipelineStrip } from "../components/PipelineStrip";

interface Props {
  msme: PortfolioRow | null;
}

export function MsmeView({ msme }: Props) {
  const bundle = useMsmeBundle(msme?.id ?? null, msme?.slug ?? null);

  useEffect(() => {
    document.title = msme ? `${msme.legal_name} — LIFELINE` : "LIFELINE";
  }, [msme]);

  if (!msme) {
    return (
      <div className="max-w-[1200px] mx-auto p-8 text-center text-slate-500">
        Select an MSME to view its financial health.
      </div>
    );
  }

  if (bundle.loading || !bundle.healthcard) {
    return (
      <div className="max-w-[1200px] mx-auto p-8">
        <div className="animate-pulse space-y-4">
          <div className="h-56 bg-white rounded-2xl shadow-card" />
          <div className="grid grid-cols-3 gap-4">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="h-32 bg-white rounded-2xl shadow-card" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  const { healthcard, buyers } = bundle;
  const totalRecOutstanding = buyers?.total_overdue ?? 0;
  const eligibleLoan = Math.round(totalRecOutstanding * 0.8);
  const withheld = healthcard.integrity_withheld || healthcard.overall_score === null;

  return (
    <div className="max-w-[1200px] mx-auto p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-[10px] uppercase tracking-widest text-slate-500 font-medium">
            {healthcard.msme.sector} · {healthcard.msme.location}
          </div>
          <h1 className="text-2xl font-semibold text-idbi-navy">{healthcard.msme.legal_name}</h1>
          {healthcard.profile_label && (
            <div className="mt-1.5 inline-flex items-center gap-1.5 text-[11px] text-idbi-navy bg-idbi-navy/5 border border-idbi-navy/10 rounded-full px-2.5 py-1">
              <Layers className="w-3 h-3" />
              Profile: {healthcard.profile_label}
            </div>
          )}
        </div>
        <PipelineStrip completedSteps={["consent", "ingestion", "evidence", "fraud_sentinel", "survival", "buyer_graph", "rescue", "explainer"]} />
      </div>

      <div className="flex gap-6">
        <div className="card flex flex-col items-center justify-center min-w-[320px]">
          {withheld ? (
            <div className="flex flex-col items-center text-center py-6">
              <div className="w-20 h-20 rounded-full bg-red-50 grid place-items-center mb-3 animate-pulseRed">
                <ShieldAlert className="w-9 h-9 text-red-500" />
              </div>
              <div className="text-lg font-semibold text-red-600">Score withheld</div>
              <div className="text-xs text-slate-500 mt-1 max-w-[240px]">
                {healthcard.withheld_reason ?? "Integrity failure — health score not published"}
              </div>
            </div>
          ) : (
            <HealthGauge score={healthcard.overall_score ?? 0} status={healthcard.overall_status as any} />
          )}
          <div className="mt-4 flex items-center gap-3 text-xs text-slate-500">
            <div>Evidence: <span className="font-medium text-idbi-navy num">{healthcard.evidence_integrity_score}</span></div>
            <span>·</span>
            <div>Confidence: <span className="font-medium text-idbi-navy num">{healthcard.confidence}%</span></div>
          </div>
        </div>
        <RunwayCountdown days={healthcard.cash_runway_days} />
      </div>

      <DimensionGrid healthcard={healthcard} />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <GrowPathPanel
          msmeId={healthcard.msme.id}
          currentRunway={healthcard.cash_runway_days}
          currentScore={healthcard.overall_score ?? 0}
          eligibleLoan={eligibleLoan}
        />
        <ReceivablesPanel data={buyers} />
      </div>
    </div>
  );
}
