import { Building2, LayoutDashboard, User2 } from "lucide-react";
import type { PortfolioRow } from "../api/types";

interface Props {
  view: "msme" | "banker";
  onViewChange: (v: "msme" | "banker") => void;
  msmes: PortfolioRow[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}

export function Header({ view, onViewChange, msmes, selectedId, onSelect }: Props) {
  return (
    <header className="bg-white sticky top-0 z-40" style={{ borderBottom: "1px solid rgba(15,23,42,0.08)" }}>
      <div className="max-w-[1320px] mx-auto px-6 h-16 flex items-center justify-between gap-6">
        <div className="flex items-center gap-3">
          <svg width="26" height="18" viewBox="0 0 26 18" fill="none" aria-hidden>
            <path
              d="M1 10.5h5.2l2.6-7 4.4 12 2.6-7H25"
              stroke="#1E3A8A"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <div>
            <div className="text-[15px] font-semibold text-idbi-navy leading-none tracking-[0.02em]">
              LIFELINE
            </div>
            <div className="micro mt-0.5 whitespace-nowrap" style={{ letterSpacing: "0.14em" }}>
              MSME Survival Intelligence · IDBI
            </div>
          </div>
        </div>

        <div className="flex items-center gap-6">
          {view === "msme" ? (
            <select
              value={selectedId ?? ""}
              onChange={(e) => onSelect(Number(e.target.value))}
              className="text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white focus:outline-none focus:border-idbi-navy"
            >
              {msmes.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.legal_name}
                </option>
              ))}
            </select>
          ) : (
            <div className="text-sm text-idbi-muted flex items-center gap-2">
              <Building2 className="w-4 h-4" />
              Portfolio: {msmes.length} MSMEs
            </div>
          )}
          <div className="flex rounded-lg bg-slate-100 p-1">
            <button
              onClick={() => onViewChange("msme")}
              className={`px-4 py-2 rounded-md text-sm font-medium flex items-center gap-2 transition-colors ${
                view === "msme" ? "bg-white text-idbi-navy shadow-sm" : "text-idbi-muted hover:text-idbi-navy"
              }`}
            >
              <User2 className="w-4 h-4" />
              MSME View
            </button>
            <button
              onClick={() => onViewChange("banker")}
              className={`px-4 py-2 rounded-md text-sm font-medium flex items-center gap-2 transition-colors ${
                view === "banker" ? "bg-white text-idbi-navy shadow-sm" : "text-idbi-muted hover:text-idbi-navy"
              }`}
            >
              <LayoutDashboard className="w-4 h-4" />
              Banker Console
            </button>
          </div>
          <span className="hidden lg:flex items-center gap-3">
            <span className="micro">IDBI Sandbox</span>
            <span className="w-px h-4" style={{ background: "rgba(15,23,42,0.08)" }} />
            <span className="text-[11px] text-idbi-muted tracking-[0.06em]">13 JUL 2026 · 09:41 IST</span>
          </span>
        </div>
      </div>
    </header>
  );
}
