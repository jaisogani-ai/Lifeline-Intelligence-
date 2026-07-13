import { useState } from "react";
import { ExternalLink, Play, Zap } from "lucide-react";
import { api } from "../api/client";
import type { PortfolioRow } from "../api/types";

interface Props {
  msmes: PortfolioRow[];
}

const ENDPOINT_GROUPS: Record<string, Array<{ path: string; method: string; desc: string }>> = {
  Analyze: [
    { path: "/msme/{id}/analyze", method: "POST", desc: "Runs full agent pipeline; returns health card + fraud + rescue" },
    { path: "/msme/{id}/pipeline", method: "GET", desc: "Per-agent status + duration for observability" },
  ],
  "Read models": [
    { path: "/msme/{id}/healthcard", method: "GET", desc: "6-dimension score + runway + SHAP drivers" },
    { path: "/msme/{id}/fraud", method: "GET", desc: "Fraud risk + detected cycles + graph payload" },
    { path: "/msme/{id}/buyers", method: "GET", desc: "Buyer-level delay analytics + concentration" },
    { path: "/msme/{id}/runway", method: "GET", desc: "Days-to-cash-out projection + daily balance" },
    { path: "/msme/{id}/rescue", method: "GET", desc: "IDBI product recommendations + reason chain" },
    { path: "/msme/{id}/explanation", method: "GET", desc: "Hinglish MSME message + structured RM brief" },
  ],
  Portfolio: [
    { path: "/msme/list", method: "GET", desc: "Portfolio table for banker console" },
    { path: "/portfolio/summary", method: "GET", desc: "Book-level headline stats" },
  ],
  Governance: [
    { path: "/governance/model-card", method: "GET", desc: "Model Card JSON for Model Risk file" },
    { path: "/governance/model-card.md", method: "GET", desc: "Markdown export for compliance filing" },
    { path: "/audit/{msme_id}", method: "GET", desc: "Hash-chain blocks for one MSME" },
    { path: "/audit/verify", method: "GET", desc: "Full-chain integrity verification" },
  ],
  Interventions: [
    { path: "/msme/{id}/rescue/simulate", method: "POST", desc: "Apply intervention, return recomputed runway" },
  ],
};

export function IntegrationTab({ msmes }: Props) {
  const [selectedId, setSelectedId] = useState<number | null>(msmes[0]?.id ?? null);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<{ ms: number; body: any } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runAnalyze = async () => {
    if (!selectedId) return;
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const { data, durationMs } = await api.timedAnalyze(selectedId);
      setResult({ ms: durationMs, body: data });
    } catch (e: any) {
      setError(String(e?.message ?? e));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="card">
        <div className="text-[10px] uppercase tracking-widest text-slate-400 font-medium mb-1">
          LIFELINE ULI / OCEN Integration Spec
        </div>
        <div className="text-xl font-semibold text-idbi-navy mb-3">
          Drop-in for IDBI i-MSME Express
        </div>
        <ArchGraphic />
        <div className="grid grid-cols-3 gap-2 mt-4 text-[11px]">
          <Fact label="Auth" value="Bearer / MTLS (pluggable)" />
          <Fact label="Data spec" value="Account Aggregator / OCEN v0.1" />
          <Fact label="Latency SLO" value="<3s per /analyze" />
        </div>
        <a
          href="/docs"
          target="_blank"
          rel="noreferrer"
          className="btn-ghost mt-4 inline-flex"
        >
          <ExternalLink className="w-4 h-4" />
          Open OpenAPI spec (Swagger UI)
        </a>
      </div>

      <div className="card">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Zap className="w-5 h-5 text-idbi-navy" />
            <div className="font-semibold text-idbi-navy">Live one-call demo</div>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={selectedId ?? ""}
              onChange={(e) => setSelectedId(Number(e.target.value))}
              className="text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white focus:outline-none focus:border-idbi-navy"
            >
              {msmes.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.legal_name}
                </option>
              ))}
            </select>
            <button onClick={runAnalyze} disabled={running} className="btn-primary">
              <Play className="w-4 h-4" />
              {running ? "Running…" : "Run /analyze"}
            </button>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-1">
            <div className="rounded-xl bg-idbi-navy text-white p-4 text-center">
              <div className="text-[10px] uppercase tracking-wider opacity-80">
                round-trip latency
              </div>
              <div className="text-4xl font-semibold num mt-1">
                {result ? `${result.ms}` : "—"}
                <span className="text-lg opacity-80"> ms</span>
              </div>
              <div
                className={`text-[11px] mt-1 ${
                  result ? (result.ms < 3000 ? "text-emerald-300" : "text-amber-300") : "opacity-60"
                }`}
              >
                {result ? (result.ms < 3000 ? "within SLO" : "over SLO") : "waiting for call"}
              </div>
            </div>
            {error && (
              <div className="mt-2 text-xs text-red-600 rounded-lg bg-red-50 border border-red-200 p-2">
                {error}
              </div>
            )}
          </div>
          <div className="col-span-2">
            <div className="rounded-xl bg-slate-900 text-slate-100 p-4 max-h-64 overflow-auto font-mono text-[11px] leading-relaxed">
              {result ? (
                <pre className="whitespace-pre-wrap break-all">
                  {JSON.stringify(previewOf(result.body), null, 2)}
                </pre>
              ) : (
                <span className="opacity-60">Response preview will appear here…</span>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {Object.entries(ENDPOINT_GROUPS).map(([group, endpoints]) => (
          <div key={group} className="card">
            <div className="text-[10px] uppercase tracking-widest text-slate-400 font-medium mb-2">
              {group}
            </div>
            <div className="space-y-2">
              {endpoints.map((e) => (
                <div key={e.path} className="flex items-start gap-2 text-xs">
                  <span
                    className={`text-[10px] font-semibold rounded px-1.5 py-0.5 mt-0.5 ${
                      e.method === "GET"
                        ? "bg-emerald-100 text-emerald-700"
                        : "bg-idbi-navy text-white"
                    }`}
                  >
                    {e.method}
                  </span>
                  <div className="flex-1">
                    <div className="font-mono text-idbi-navy">{e.path}</div>
                    <div className="text-slate-500 mt-0.5">{e.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ArchGraphic() {
  return (
    <div className="mt-2 rounded-xl bg-slate-50 p-4">
      <svg viewBox="0 0 640 90" className="w-full h-auto">
        <defs>
          <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill="#0A0F1E" />
          </marker>
        </defs>
        <rect x="20" y="25" width="160" height="40" rx="10" fill="#0A0F1E" />
        <text x="100" y="50" fill="#fff" fontFamily="Inter, sans-serif" fontSize="12" textAnchor="middle">IDBI i-MSME Express</text>
        <line x1="180" y1="45" x2="230" y2="45" stroke="#0A0F1E" strokeWidth="2" markerEnd="url(#arr)" />
        <rect x="240" y="25" width="160" height="40" rx="10" fill="#1E3A8A" />
        <text x="320" y="50" fill="#fff" fontFamily="Inter, sans-serif" fontSize="12" textAnchor="middle">LIFELINE API</text>
        <line x1="400" y1="45" x2="450" y2="45" stroke="#0A0F1E" strokeWidth="2" markerEnd="url(#arr)" />
        <rect x="460" y="25" width="160" height="40" rx="10" fill="#059669" />
        <text x="540" y="50" fill="#fff" fontFamily="Inter, sans-serif" fontSize="12" textAnchor="middle">Decision + Audit</text>
      </svg>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2">
      <div className="text-[10px] uppercase tracking-wider text-slate-400 font-medium">{label}</div>
      <div className="text-idbi-navy font-medium mt-0.5">{value}</div>
    </div>
  );
}

function previewOf(body: any) {
  if (!body) return {};
  return {
    msme_id: body.msme_id,
    duration_ms: body.duration_ms,
    evidence_integrity: body.evidence?.evidence_integrity_score,
    fraud_risk: body.fraud?.fraud_risk,
    cycles_detected: body.fraud?.cycles?.length,
    cash_runway_days: body.survival?.cash_runway_days,
    confidence: body.survival?.confidence,
    top_recommendation: body.rescue?.recommendations?.[0]?.product,
    pipeline_steps: body.pipeline?.steps?.length,
  };
}
