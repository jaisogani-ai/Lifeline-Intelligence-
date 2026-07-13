import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import type { FraudGraphPayload } from "../api/types";

interface Props {
  graph: FraudGraphPayload;
  height?: number;
}

export function FraudGraph({ graph, height = 460 }: Props) {
  const ref = useRef<any>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const dataRef = useRef({ nodes: [] as any[], links: [] as any[] });
  const [width, setWidth] = useState<number>(0);

  useEffect(() => {
    if (!containerRef.current) return;
    const el = containerRef.current;
    const measure = () => setWidth(el.clientWidth || 800);
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const data = useMemo(() => {
    const nodes = graph.nodes.map((n) => ({
      id: n.id,
      inCycle: n.in_cycle,
      isMsme: n.type === "msme",
      weight: Math.log10(1 + n.credit + n.debit),
      // Layout hints from the backend: lock the MSME centre + fraud ring nodes.
      fx: n.fx,
      fy: n.fy,
      ring: n.ring,
    }));
    const links = graph.links.map((l) => ({
      source: l.source,
      target: l.target,
      amount: l.amount,
      inCycle: l.in_cycle,
      firstTs: l.first_ts,
      lastTs: l.last_ts,
    }));
    dataRef.current = { nodes, links };
    return { nodes, links };
  }, [graph]);

  useEffect(() => {
    const t = setTimeout(() => {
      ref.current?.zoomToFit?.(600, 40);
    }, 900);
    return () => clearTimeout(t);
  }, [graph]);

  return (
    <div ref={containerRef} className="relative w-full" style={{ height }}>
      <ForceGraph2D
        ref={ref}
        graphData={data}
        height={height}
        width={width || 800}
        backgroundColor="#0A0F1E"
        linkColor={(l: any) => (l.inCycle ? "#DC2626" : "rgba(148,163,184,0.18)")}
        linkWidth={(l: any) => (l.inCycle ? 2.5 : 1)}
        linkDirectionalArrowLength={(l: any) => (l.inCycle ? 8 : 4)}
        linkDirectionalArrowRelPos={0.85}
        linkLineDash={(l: any) => (l.inCycle ? [8, 6] : undefined) as any}
        linkLabel={(l: any) =>
          `₹${(l.amount / 1e5).toFixed(1)}L · ${l.firstTs ?? "?"}→${l.lastTs ?? "?"}`
        }
        cooldownTicks={200}
        onEngineStop={() => ref.current?.zoomToFit?.(400, 30)}
        nodeCanvasObject={(node: any, ctx, globalScale) => {
          const radius = Math.max(6, 5 + (node.weight ?? 1) * 2);
          ctx.beginPath();
          ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
          ctx.fillStyle = node.isMsme
            ? "#3B5BDB"
            : node.inCycle
            ? "#B91C1C"
            : "#475569";
          ctx.fill();
          ctx.lineWidth = 1.5;
          ctx.strokeStyle = node.inCycle ? "#F87171" : "rgba(148,163,184,0.4)";
          ctx.stroke();

          const fontSize = Math.max(8, 11 / globalScale);
          ctx.font = `${fontSize}px Inter, sans-serif`;
          ctx.fillStyle = node.inCycle ? "#F87171" : "#94A3B8";
          ctx.textAlign = "center";
          ctx.textBaseline = "top";
          const label = String(node.id).length > 24 ? String(node.id).slice(0, 22) + "…" : node.id;
          ctx.fillText(label, node.x, node.y + radius + 3);
        }}
      />
      <div className="absolute top-3 left-3 flex items-center gap-3 text-[11px] text-white/70">
        <div className="flex items-center gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full" style={{ background: "#3B5BDB" }} />
          <span>MSME</span>
        </div>
        <div className="flex items-center gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full" style={{ background: "#B91C1C" }} />
          <span>Detected fraud ring</span>
        </div>
        <div className="flex items-center gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full" style={{ background: "#475569" }} />
          <span>Counterparty</span>
        </div>
      </div>
      {graph.cycles.length > 0 && (
        <div className="absolute top-3 right-3 rounded-lg bg-red-500/10 border border-red-500/40 text-red-200 px-3 py-1.5 text-xs backdrop-blur">
          {graph.cycles.length} circular ring{graph.cycles.length > 1 ? "s" : ""} detected
        </div>
      )}
    </div>
  );
}
