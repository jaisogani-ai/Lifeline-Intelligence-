import { useEffect, useMemo, useState } from "react";
import { Header } from "./components/Header";
import { MsmeView } from "./views/MsmeView";
import { BankerConsole } from "./views/BankerConsole";
import { useMsmeList } from "./hooks/useMsmeData";
import { useDemoMode } from "./hooks/useDemoMode";
import type { PortfolioRow } from "./api/types";

export default function App() {
  const { rows, loading } = useMsmeList();
  const demo = useDemoMode();

  // Deep links: /?view=banker&tab=fraud&msme=suresh — used for demos & docs.
  const deep = useMemo(() => {
    const p = new URLSearchParams(window.location.search);
    return { view: p.get("view"), tab: p.get("tab"), msme: p.get("msme") };
  }, []);

  const [view, setView] = useState<"msme" | "banker">(
    deep.view === "banker" ? "banker" : "msme",
  );
  const [selectedId, setSelectedId] = useState<number | null>(null);

  useEffect(() => {
    if (!rows.length) return;
    if (deep.msme && selectedId == null) {
      const match = rows.find((r) => r.slug === deep.msme);
      if (match) {
        setSelectedId(match.id);
        return;
      }
    }
    if (selectedId == null) setSelectedId(rows[0].id);
  }, [rows, selectedId, deep.msme]);

  const activeMsme = useMemo<PortfolioRow | null>(
    () => rows.find((r) => r.id === selectedId) ?? null,
    [rows, selectedId],
  );

  // Demo choreography state derived from demo.stage.
  const demoAutoTab = useMemo(() => {
    switch (demo.stage) {
      case "meera_rescue_open":
      case "meera_rescue_approved":
        return "rescue" as const;
      case "suresh_fraud_revealed":
        return "fraud" as const;
      default:
        return null;
    }
  }, [demo.stage]);

  // Auto-drive the demo timeline.
  useEffect(() => {
    if (!demo.active) return;
    const meera = rows.find((r) => r.slug === "meera");
    const suresh = rows.find((r) => r.slug === "suresh");
    switch (demo.stage) {
      case "meera_loading":
        if (meera) setSelectedId(meera.id);
        setView("msme");
        setTimeout(demo.advance, 1200);
        break;
      case "meera_card":
        setView("msme");
        setTimeout(demo.advance, 2400);
        break;
      case "meera_rescue_open":
        setView("banker");
        setTimeout(demo.advance, 2000);
        break;
      case "meera_rescue_approved":
        setTimeout(demo.advance, 2200);
        break;
      case "suresh_loading":
        if (suresh) setSelectedId(suresh.id);
        setView("msme");
        setTimeout(demo.advance, 1400);
        break;
      case "suresh_card":
        setView("banker");
        setTimeout(demo.advance, 1600);
        break;
      case "suresh_fraud_revealed":
        break;
      default:
        break;
    }
  }, [demo.stage, demo.active, demo.advance, rows]);

  const highlightedProduct =
    demo.stage === "meera_rescue_open" || demo.stage === "meera_rescue_approved"
      ? "Invoice Discounting / TReDS"
      : null;

  return (
    <div className="min-h-screen">
      <Header
        view={view}
        onViewChange={setView}
        msmes={rows}
        selectedId={selectedId}
        onSelect={setSelectedId}
      />
      {loading && (
        <div className="max-w-[1200px] mx-auto p-8 text-sm text-slate-500">
          Loading portfolio…
        </div>
      )}
      {!loading && view === "msme" && <MsmeView msme={activeMsme} />}
      {!loading && view === "banker" && (
        <BankerConsole
          rows={rows}
          autoTab={demoAutoTab ?? (deep.tab as any) ?? null}
          autoSelectedId={demo.active || deep.msme ? selectedId : null}
          highlightedProduct={highlightedProduct}
        />
      )}
      {demo.active && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 rounded-full bg-idbi-navy text-white text-xs px-4 py-2 shadow-lg z-30">
          Demo mode · stage {demo.stage} · press D to exit
        </div>
      )}
    </div>
  );
}
