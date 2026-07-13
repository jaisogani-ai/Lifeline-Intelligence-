import { useEffect, useMemo, useState } from "react";
import { AlertOctagon, Briefcase, FileText, GitBranch, ListChecks, ShieldCheck } from "lucide-react";
import type { PortfolioRow, PortfolioSummary } from "../api/types";
import { api } from "../api/client";
import { useMsmeBundle } from "../hooks/useMsmeData";
import { PortfolioCommandCenter } from "../components/PortfolioCommandCenter";
import { PortfolioTable } from "../components/PortfolioTable";
import { DetailDrawer } from "../components/DetailDrawer";
import { FraudGraph } from "../components/FraudGraph";
import { RescuePanel } from "../components/RescuePanel";
import { AuditTimeline } from "../components/AuditTimeline";
import { ModelCardExport } from "../components/ModelCardExport";
import { IntegrationTab } from "../components/IntegrationTab";
import { ActionQueue } from "../components/ActionQueue";
import { AgentTranscript } from "../components/AgentTranscript";

type Tab = "queue" | "portfolio" | "fraud" | "rescue" | "audit" | "integration";

interface Props {
  rows: PortfolioRow[];
  autoTab?: Tab | null;
  autoSelectedId?: number | null;
  onApproveHook?: (product: string, result: any) => void;
  highlightedProduct?: string | null;
  onDrawerRow?: (row: PortfolioRow | null) => void;
}

export function BankerConsole({ rows, autoTab, autoSelectedId, onApproveHook, highlightedProduct, onDrawerRow }: Props) {
  const [tab, setTab] = useState<Tab>("queue");
  const [selected, setSelected] = useState<PortfolioRow | null>(null);
  const [summary, setSummary] = useState<PortfolioSummary | undefined>();

  const focusRow = useMemo(() => {
    if (autoSelectedId) return rows.find((r) => r.id === autoSelectedId) ?? null;
    return selected;
  }, [autoSelectedId, rows, selected]);

  const focusBundle = useMsmeBundle(focusRow?.id ?? null, focusRow?.slug ?? null);

  useEffect(() => {
    api.portfolio().then(setSummary).catch(() => setSummary(undefined));
  }, [rows]);

  useEffect(() => {
    if (autoTab) setTab(autoTab);
  }, [autoTab]);

  useEffect(() => {
    if (autoSelectedId) {
      const row = rows.find((r) => r.id === autoSelectedId);
      if (row) setSelected(row);
    }
  }, [autoSelectedId, rows]);

  const handleApprove = async (product: string) => {
    if (!focusRow) return;
    const res = await api.simulate(focusRow.id, product);
    setSummary(await api.portfolio());
    onApproveHook?.(product, res);
  };

  return (
    <div className="max-w-[1400px] mx-auto p-6 space-y-6">
      <PortfolioCommandCenter summary={summary} />

      <div className="flex items-center gap-2 border-b border-slate-200 -mb-4">
        <TabButton
          active={tab === "queue"}
          onClick={() => setTab("queue")}
          icon={<ListChecks className="w-4 h-4" />}
        >
          Action Queue
        </TabButton>
        <TabButton
          active={tab === "portfolio"}
          onClick={() => setTab("portfolio")}
          icon={<Briefcase className="w-4 h-4" />}
        >
          Portfolio
        </TabButton>
        <TabButton
          active={tab === "fraud"}
          onClick={() => setTab("fraud")}
          icon={<AlertOctagon className="w-4 h-4" />}
        >
          Fraud Forensics
        </TabButton>
        <TabButton
          active={tab === "rescue"}
          onClick={() => setTab("rescue")}
          icon={<ShieldCheck className="w-4 h-4" />}
        >
          Rescue
        </TabButton>
        <TabButton
          active={tab === "audit"}
          onClick={() => setTab("audit")}
          icon={<FileText className="w-4 h-4" />}
        >
          Audit
        </TabButton>
        <TabButton
          active={tab === "integration"}
          onClick={() => setTab("integration")}
          icon={<GitBranch className="w-4 h-4" />}
        >
          Integration
        </TabButton>
      </div>

      {tab === "queue" && (
        <ActionQueue
          rows={rows}
          onOpen={(row) => {
            setSelected(row);
            setTab("portfolio");
          }}
        />
      )}

      {tab === "portfolio" && (
        <PortfolioTable
          rows={rows}
          activeId={selected?.id ?? null}
          onSelect={(row) => {
            setSelected(row);
            onDrawerRow?.(row);
          }}
        />
      )}

      {tab === "fraud" && (
        <div className="space-y-3">
          <FraudTargetPicker rows={rows} selected={focusRow} onSelect={setSelected} />
          {focusBundle.fraud?.graph && focusRow ? (
            <div className="card p-0 overflow-hidden">
              <FraudGraph graph={focusBundle.fraud.graph} height={520} />
              <div className="p-4 space-y-2">
                {focusBundle.fraud.evidence.map((ev, i) => (
                  <div key={i} className="text-xs text-slate-600 flex gap-2">
                    <span
                      className={`text-[10px] font-semibold rounded px-2 py-0.5 uppercase ${
                        ev.severity === "critical"
                          ? "bg-red-100 text-red-700"
                          : ev.severity === "high"
                          ? "bg-amber-100 text-amber-700"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {ev.severity}
                    </span>
                    <span>{ev.message}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="card text-slate-500 text-sm">Select an MSME to inspect its transaction graph.</div>
          )}
        </div>
      )}

      {tab === "rescue" && (
        <div className="space-y-4">
          <FraudTargetPicker rows={rows} selected={focusRow} onSelect={setSelected} />
          {focusRow ? (
            <>
              <RescuePanel
                rescue={focusBundle.rescue}
                explanation={focusBundle.explanation}
                onApprove={handleApprove}
                highlightedProduct={highlightedProduct}
              />
              <AgentTranscript msmeId={focusRow.id} slug={focusRow.slug} />
            </>
          ) : (
            <div className="card text-slate-500 text-sm">Select an MSME to view rescue actions.</div>
          )}
        </div>
      )}

      {tab === "audit" && (
        <div className="space-y-4">
          <ModelCardExport />
          {focusRow ? (
            <AuditTimeline msmeId={focusRow.id} />
          ) : (
            <div className="card text-slate-500 text-sm">Select an MSME to inspect its audit trail.</div>
          )}
        </div>
      )}

      {tab === "integration" && <IntegrationTab msmes={rows} />}

      <DetailDrawer
        row={selected && tab === "portfolio" ? selected : null}
        onClose={() => setSelected(null)}
      />
    </div>
  );
}

function TabButton({
  active,
  onClick,
  icon,
  children,
}: {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-4 py-3 border-b-2 text-sm font-medium transition-colors ${
        active
          ? "border-idbi-navy text-idbi-navy"
          : "border-transparent text-slate-500 hover:text-idbi-navy"
      }`}
    >
      {icon}
      {children}
    </button>
  );
}

function FraudTargetPicker({
  rows,
  selected,
  onSelect,
}: {
  rows: PortfolioRow[];
  selected: PortfolioRow | null;
  onSelect: (r: PortfolioRow) => void;
}) {
  return (
    <div className="card flex items-center gap-3">
      <span className="text-xs text-slate-500 uppercase tracking-wider">MSME</span>
      <select
        value={selected?.id ?? ""}
        onChange={(e) => {
          const r = rows.find((row) => row.id === Number(e.target.value));
          if (r) onSelect(r);
        }}
        className="text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white focus:outline-none focus:border-idbi-navy"
      >
        <option value="">Select…</option>
        {rows.map((r) => (
          <option key={r.id} value={r.id}>
            {r.legal_name} · {r.fraud_risk} fraud
          </option>
        ))}
      </select>
    </div>
  );
}
