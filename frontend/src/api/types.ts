export interface MSMEBrief {
  id: number;
  slug: string;
  legal_name: string;
  sector: string;
  location: string;
  thin_file: boolean;
  persona_tag: string;
}

export interface PortfolioRow extends MSMEBrief {
  overall_score: number | null;
  overall_status: "green" | "amber" | "red" | "withheld";
  integrity_withheld: boolean;
  borrower_profile: string | null;
  cash_runway_days: number;
  confidence: number;
  fraud_risk: "LOW" | "MED" | "HIGH" | "UNKNOWN";
  evidence_integrity_score: number;
  has_analysis: boolean;
}

export interface DimensionScore {
  score: number;
  status: "green" | "amber" | "red";
  trend: number[];
  explanation: string;
}

export interface HealthCard {
  msme: MSMEBrief;
  overall_score: number | null;
  overall_status: "green" | "amber" | "red" | "withheld";
  integrity_withheld: boolean;
  withheld_reason: string | null;
  borrower_profile: string | null;
  profile_label: string | null;
  cash_runway_days: number;
  confidence: number;
  dimensions: Record<string, DimensionScore>;
  top_drivers: Array<{
    feature: string;
    impact: number;
    direction: string;
    human?: string;
  }>;
  evidence_integrity_score: number;
  fraud_risk: string;
  daily_balance_projection: number[];
}

export interface FraudGraphPayload {
  nodes: Array<{
    id: string;
    type: "msme" | "counterparty";
    credit: number;
    debit: number;
    in_cycle: boolean;
    fx?: number;
    fy?: number;
    ring?: "center" | "fraud" | "orbit";
  }>;
  links: Array<{
    source: string;
    target: string;
    amount: number;
    count: number;
    in_cycle: boolean;
    first_ts?: string;
    last_ts?: string;
  }>;
  cycles: string[][];
}

export interface FraudResult {
  fraud_risk: "LOW" | "MED" | "HIGH";
  cycles: string[][];
  burst_months: string[];
  round_number_ratio: number;
  evidence: Array<{
    code: string;
    severity: string;
    message: string;
    [k: string]: any;
  }>;
  graph: FraudGraphPayload;
}

export interface BuyerInfo {
  name: string;
  avg_delay_days: number;
  pays_early: boolean;
  delay_trend: number;
  concentration: number;
  receivables_outstanding: number;
  overdue_outstanding: number;
  risk_score: number;
  status: "green" | "amber" | "red";
}

export interface BuyerGraphResult {
  buyers: BuyerInfo[];
  concentration_warning: boolean;
  total_receivables: number;
  total_overdue: number;
}

export interface RescueRecommendation {
  product: string;
  action: string;
  eligible_amount: number;
  tenor_months: number;
  reason_chain: string[];
  required_docs: string[];
  projected_runway_after: number | null;
}

export interface RescueResult {
  recommendations: RescueRecommendation[];
  decision: "approve" | "decline" | "monitor";
}

export interface ExplanationResult {
  msme_explanation_hi: string;
  rm_brief: {
    summary_5_lines: string[];
    risk_flags: string[];
    missing_docs: string[];
    recommended_action: string;
    sanction_paragraph: string;
  };
  source: "cache" | "anthropic" | "template";
}

export interface PipelineStep {
  agent: string;
  status: "ok" | "error";
  duration_ms: number;
  started_at: string | null;
}

export interface PipelineResult {
  msme_id: number;
  steps: PipelineStep[];
  total_duration_ms: number;
}

export interface ActionQueueEntry {
  rank: number;
  msme_id: number;
  legal_name: string;
  borrower_profile: string | null;
  lane: "risk" | "grow";
  priority_score: number;
  why: string;
  recommended_action: string;
  revenue_opportunity_inr: number;
  runway_days: number;
  confidence: number;
}

export interface ActionQueueResult {
  queue: ActionQueueEntry[];
  generated_at: string;
}

export interface TranscriptEntry {
  agent: string;
  verdict: string;
  severity: "info" | "ok" | "warn" | "critical";
  duration_ms: number;
}

export interface TranscriptResult {
  msme_id: number;
  entries: TranscriptEntry[];
}

export interface WhatIfResult {
  applied_actions: string[];
  boost: number;
  overall_score: number;
  overall_status: "green" | "amber" | "red";
  cash_runway_days: number;
  runway_before: number;
  eligible_ticket_inr: number;
}

export interface PortfolioSummary {
  financeable_receivables_lakhs: number;
  fraud_exposure_blocked_lakhs: number;
  rescued_count: number;
  ntc_onboarded_count: number;
  portfolio_size: number;
  generated_at: string;
}

export interface AuditBlock {
  index: number;
  ts: string;
  agent: string;
  msme_id: number | null;
  input_hash: string;
  output_hash: string;
  prev_hash: string;
  sha256: string;
}

export interface AuditVerifyResult {
  valid: boolean;
  length: number;
  broken_at: number | null;
  head_hash: string | null;
}

export interface ModelCard {
  model_type: string;
  training_data: string;
  features: Array<{ name: string; type: string; description: string }>;
  shap_global_importance: Record<string, number>;
  known_limitations: string[];
  fairness_note: string;
  hash_chain_head: {
    index: number | null;
    sha256: string | null;
    chain_valid: boolean;
    chain_length: number;
  };
  generated_at: string;
}
