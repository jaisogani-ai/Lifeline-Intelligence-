import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp } from "lucide-react";
import type { PortfolioRow } from "../api/types";
import { fraudBadgeClass, statusClass } from "../lib/colors";

interface Props {
  rows: PortfolioRow[];
  onSelect: (row: PortfolioRow) => void;
  activeId?: number | null;
}

type SortKey =
  | "legal_name"
  | "overall_score"
  | "cash_runway_days"
  | "fraud_risk"
  | "evidence_integrity_score"
  | "confidence";

export function PortfolioTable({ rows, onSelect, activeId }: Props) {
  const [sortKey, setSortKey] = useState<SortKey>("overall_score");
  const [dir, setDir] = useState<"asc" | "desc">("desc");

  const sorted = useMemo(() => {
    const copy = [...rows];
    copy.sort((a, b) => {
      const av = a[sortKey] as any;
      const bv = b[sortKey] as any;
      if (typeof av === "string" || typeof bv === "string") {
        return dir === "asc"
          ? String(av ?? "").localeCompare(String(bv ?? ""))
          : String(bv ?? "").localeCompare(String(av ?? ""));
      }
      const an = av ?? -1;
      const bn = bv ?? -1;
      return dir === "asc" ? an - bn : bn - an;
    });
    return copy;
  }, [rows, sortKey, dir]);

  const toggle = (k: SortKey) => {
    if (k === sortKey) setDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortKey(k);
      setDir("desc");
    }
  };

  return (
    <div className="card overflow-hidden p-0">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-[10px] uppercase tracking-wider text-slate-500 border-b border-slate-100 bg-slate-50">
            <Th onClick={() => toggle("legal_name")} active={sortKey === "legal_name"} dir={dir}>MSME</Th>
            <Th onClick={() => toggle("overall_score")} active={sortKey === "overall_score"} dir={dir} right>Health</Th>
            <Th onClick={() => toggle("cash_runway_days")} active={sortKey === "cash_runway_days"} dir={dir} right>Runway</Th>
            <Th onClick={() => toggle("fraud_risk")} active={sortKey === "fraud_risk"} dir={dir}>Fraud</Th>
            <Th onClick={() => toggle("evidence_integrity_score")} active={sortKey === "evidence_integrity_score"} dir={dir} right>Evidence</Th>
            <Th onClick={() => toggle("confidence")} active={sortKey === "confidence"} dir={dir} right>Confidence</Th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => {
            const isActive = row.id === activeId;
            const highRow = row.fraud_risk === "HIGH";
            return (
              <tr
                key={row.id}
                onClick={() => onSelect(row)}
                className={`border-b border-slate-50 cursor-pointer transition-colors ${
                  isActive ? "bg-idbi-navy/5" : "hover:bg-slate-50"
                } ${highRow ? "animate-pulseRed" : ""}`}
              >
                <td className="px-4 py-3">
                  <div className="font-medium text-idbi-navy">{row.legal_name}</div>
                  <div className="text-[11px] text-slate-500">{row.sector} · {row.location}</div>
                </td>
                <td className="px-4 py-3 text-right">
                  {row.integrity_withheld || row.overall_score === null ? (
                    <span className="pill-red">Integrity failure</span>
                  ) : (
                    <span className={`num font-semibold ${
                      row.overall_status === "green" ? "text-emerald-600" :
                      row.overall_status === "amber" ? "text-amber-600" : "text-red-600"
                    }`}>
                      {row.overall_score}
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 text-right">
                  <span className={`num font-medium ${
                    row.cash_runway_days >= 90 ? "text-emerald-600" :
                    row.cash_runway_days >= 30 ? "text-amber-600" : "text-red-600"
                  }`}>
                    {row.cash_runway_days}d
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className={fraudBadgeClass(row.fraud_risk)}>{row.fraud_risk}</span>
                </td>
                <td className="px-4 py-3 text-right num">{row.evidence_integrity_score}</td>
                <td className="px-4 py-3 text-right num">{row.confidence}%</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Th({
  onClick,
  active,
  dir,
  right,
  children,
}: {
  onClick: () => void;
  active: boolean;
  dir: "asc" | "desc";
  right?: boolean;
  children: React.ReactNode;
}) {
  return (
    <th
      onClick={onClick}
      className={`px-4 py-3 font-medium select-none cursor-pointer ${right ? "text-right" : ""}`}
    >
      <span className={`inline-flex items-center gap-1 ${active ? "text-idbi-navy" : ""}`}>
        {children}
        {active && (dir === "asc" ? <ArrowUp className="w-3 h-3" /> : <ArrowDown className="w-3 h-3" />)}
      </span>
    </th>
  );
}
