import { useEffect, useState } from "react";
import { ShieldCheck, ShieldX, RefreshCw } from "lucide-react";
import { api } from "../api/client";
import type { AuditBlock, AuditVerifyResult } from "../api/types";

interface Props {
  msmeId: number;
}

export function AuditTimeline({ msmeId }: Props) {
  const [blocks, setBlocks] = useState<AuditBlock[]>([]);
  const [verify, setVerify] = useState<AuditVerifyResult | null>(null);
  const [verifying, setVerifying] = useState(false);

  useEffect(() => {
    api.auditBlocks(msmeId).then(setBlocks).catch(() => setBlocks([]));
  }, [msmeId]);

  const runVerify = async () => {
    setVerifying(true);
    try {
      const v = await api.auditVerify();
      setVerify(v);
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <div className="font-semibold text-idbi-navy">Audit trail</div>
          <div className="text-xs text-slate-500">
            Every agent run is hashed and chained. Tamper-evident by construction.
          </div>
        </div>
        <button onClick={runVerify} disabled={verifying} className="btn-primary">
          {verifying ? (
            <RefreshCw className="w-4 h-4 animate-spin" />
          ) : verify?.valid ? (
            <ShieldCheck className="w-4 h-4" />
          ) : verify && !verify.valid ? (
            <ShieldX className="w-4 h-4" />
          ) : (
            <ShieldCheck className="w-4 h-4" />
          )}
          Verify chain
        </button>
      </div>
      {verify && (
        <div
          className={`rounded-xl p-3 text-sm font-medium ${
            verify.valid
              ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
              : "bg-red-50 text-red-700 border border-red-200"
          }`}
        >
          {verify.valid
            ? `Chain integrity verified · ${verify.length} blocks · head ${verify.head_hash?.slice(0, 16)}…`
            : `Chain compromised at block ${verify.broken_at}`}
        </div>
      )}
      <ol className="relative border-l border-slate-200 ml-3 space-y-3">
        {blocks.map((b) => (
          <li key={b.index} className="ml-4">
            <div className="absolute -left-1.5 w-3 h-3 rounded-full bg-idbi-navy border-2 border-white" />
            <div className="card p-3">
              <div className="flex items-center justify-between mb-1">
                <div className="text-sm font-medium text-idbi-navy">
                  #{b.index} · {b.agent}
                </div>
                <div className="text-[10px] text-slate-400 num">
                  {new Date(b.ts).toLocaleTimeString()}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-[10px] font-mono text-slate-500">
                <div title="input hash">in: {b.input_hash.slice(0, 14)}…</div>
                <div title="output hash">out: {b.output_hash.slice(0, 14)}…</div>
                <div title="prev">prev: {b.prev_hash.slice(0, 14)}…</div>
                <div title="sha256" className="text-idbi-navy">
                  hash: {b.sha256.slice(0, 14)}…
                </div>
              </div>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
