/**
 * Fetch wrapper with automatic mock-data fallback.
 *
 * If a fetch fails (backend down, network error, non-2xx), we swap in a matching
 * JSON from `/mockData/`. This is the guarantee that the demo runs even if the
 * backend crashes mid-presentation.
 */
import type {
  ActionQueueResult,
  AuditBlock,
  AuditVerifyResult,
  BuyerGraphResult,
  ExplanationResult,
  FraudResult,
  HealthCard,
  ModelCard,
  PipelineResult,
  PortfolioRow,
  PortfolioSummary,
  RescueResult,
  TranscriptResult,
  WhatIfResult,
} from "./types";

const BASE_URL =
  import.meta.env.VITE_API_BASE ??
  (["5173", "5174"].includes(window.location.port)
    ? "" // vite dev — proxied to :8000
    : ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://localhost:8000" // local `vite preview` without proxy
    : ""); // deployed (HF Spaces etc.) — FastAPI serves frontend, same origin

async function fetchWithFallback<T>(url: string, opts?: RequestInit, mockKey?: string): Promise<T> {
  try {
    const res = await fetch(BASE_URL + url, {
      ...opts,
      headers: { "Content-Type": "application/json", ...(opts?.headers ?? {}) },
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } catch (err) {
    console.warn(`[api] fallback for ${url}:`, err);
    if (!mockKey) throw err;
    const mock = await import(/* @vite-ignore */ `/mockData/${mockKey}.json`);
    return mock.default as T;
  }
}

async function fetchTimed<T>(url: string, opts?: RequestInit): Promise<{ data: T; durationMs: number }> {
  const t0 = performance.now();
  try {
    const res = await fetch(BASE_URL + url, {
      ...opts,
      headers: { "Content-Type": "application/json", ...(opts?.headers ?? {}) },
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as T;
    const durationMs = Math.round(performance.now() - t0);
    return { data, durationMs };
  } catch (err) {
    console.warn(`[api] timed call failed for ${url}:`, err);
    throw err;
  }
}

export const api = {
  listMsmes: () => fetchWithFallback<PortfolioRow[]>("/msme/list", undefined, "msme-list"),
  analyze: (id: number) =>
    fetchTimed<any>(`/msme/${id}/analyze`, { method: "POST", body: "{}" }),
  healthcard: (id: number, slug: string) =>
    fetchWithFallback<HealthCard>(`/msme/${id}/healthcard`, undefined, `${slug}-healthcard`),
  fraud: (id: number, slug: string) =>
    fetchWithFallback<FraudResult>(`/msme/${id}/fraud`, undefined, `${slug}-fraud`),
  buyers: (id: number, slug: string) =>
    fetchWithFallback<BuyerGraphResult>(`/msme/${id}/buyers`, undefined, `${slug}-buyers`),
  runway: (id: number, slug: string) =>
    fetchWithFallback<{ cash_runway_days: number; daily_balance_projection: number[]; confidence: number }>(
      `/msme/${id}/runway`,
      undefined,
      `${slug}-runway`,
    ),
  rescue: (id: number, slug: string) =>
    fetchWithFallback<RescueResult>(`/msme/${id}/rescue`, undefined, `${slug}-rescue`),
  explanation: (id: number, slug: string) =>
    fetchWithFallback<ExplanationResult>(`/msme/${id}/explanation`, undefined, `${slug}-explanation`),
  pipeline: (id: number) => fetchWithFallback<PipelineResult>(`/msme/${id}/pipeline`),
  simulate: (id: number, product: string) =>
    fetchWithFallback<{
      product: string;
      amount_applied: number;
      runway_before: number;
      runway_after: number;
    }>(`/msme/${id}/rescue/simulate`, {
      method: "POST",
      body: JSON.stringify({ product }),
    }),
  portfolio: () => fetchWithFallback<PortfolioSummary>("/portfolio/summary", undefined, "portfolio-summary"),
  actionQueue: () => fetchWithFallback<ActionQueueResult>("/portfolio/action-queue", undefined, "action-queue"),
  transcript: (id: number, slug: string) =>
    fetchWithFallback<TranscriptResult>(`/msme/${id}/transcript`, undefined, `${slug}-transcript`),
  whatif: (id: number, actions: string[], boost: number) =>
    fetchWithFallback<WhatIfResult>(`/msme/${id}/whatif`, {
      method: "POST",
      body: JSON.stringify({ actions, boost }),
    }),
  modelCard: () => fetchWithFallback<ModelCard>("/governance/model-card", undefined, "model-card"),
  auditBlocks: (id: number) => fetchWithFallback<AuditBlock[]>(`/audit/${id}`),
  auditVerify: () => fetchWithFallback<AuditVerifyResult>("/audit/verify"),
  timedAnalyze: (id: number) => fetchTimed<any>(`/msme/${id}/analyze`, { method: "POST", body: "{}" }),
};
