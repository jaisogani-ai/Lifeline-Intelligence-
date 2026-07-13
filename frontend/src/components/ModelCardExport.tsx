import { useEffect, useState } from "react";
import { BadgeCheck, Download, FileCode } from "lucide-react";
import { api } from "../api/client";
import type { ModelCard } from "../api/types";
import { humanFeature } from "../lib/format";

export function ModelCardExport() {
  const [card, setCard] = useState<ModelCard | null>(null);

  useEffect(() => {
    api.modelCard().then(setCard).catch(() => setCard(null));
  }, []);

  const downloadJson = () => {
    if (!card) return;
    const blob = new Blob([JSON.stringify(card, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    triggerDownload(url, "lifeline-model-card.json");
  };

  const downloadMarkdown = async () => {
    const res = await fetch("/governance/model-card.md").catch(() => null);
    if (!res || !res.ok) {
      alert("Backend offline — could not download markdown");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    triggerDownload(url, "lifeline-model-card.md");
  };

  if (!card) return null;

  const sortedShap = Object.entries(card.shap_global_importance).sort((a, b) => b[1] - a[1]);
  const maxShap = Math.max(...sortedShap.map((kv) => kv[1]), 0.0001);

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <BadgeCheck className="w-5 h-5 text-emerald-600" />
            <div className="font-semibold text-idbi-navy">Model Governance Pack</div>
          </div>
          <div className="text-xs text-slate-500">
            RBI-compliance artefact for the Model Risk team. Chain head:
            <span className="font-mono ml-1">{card.hash_chain_head.sha256?.slice(0, 16)}…</span>
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={downloadMarkdown} className="btn-ghost">
            <Download className="w-4 h-4" />
            .md
          </button>
          <button onClick={downloadJson} className="btn-primary">
            <FileCode className="w-4 h-4" />
            .json
          </button>
        </div>
      </div>

      <Section title="Model">
        <div className="text-sm text-slate-700">{card.model_type}</div>
      </Section>
      <Section title="Training data">
        <div className="text-xs text-slate-600 leading-relaxed">{card.training_data}</div>
      </Section>
      <Section title="Global SHAP importance">
        <div className="space-y-1.5">
          {sortedShap.map(([name, val]) => (
            <div key={name} className="flex items-center gap-3 text-xs">
              <div className="w-40 text-slate-600 truncate" title={name}>
                {humanFeature(name)}
              </div>
              <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full bg-idbi-navy"
                  style={{ width: `${(val / maxShap) * 100}%` }}
                />
              </div>
              <div className="w-14 text-right num text-slate-500">{val.toFixed(3)}</div>
            </div>
          ))}
        </div>
      </Section>
      <Section title="Known limitations">
        <ul className="text-xs text-slate-600 space-y-1">
          {card.known_limitations.map((l, i) => (
            <li key={i}>· {l}</li>
          ))}
        </ul>
      </Section>
      <Section title="Fairness">
        <div className="text-xs text-slate-600 leading-relaxed">{card.fairness_note}</div>
      </Section>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-slate-400 font-medium mb-1.5">
        {title}
      </div>
      {children}
    </div>
  );
}

function triggerDownload(url: string, filename: string) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
