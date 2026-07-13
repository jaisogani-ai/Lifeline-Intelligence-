export function formatLakh(value: number): string {
  if (!Number.isFinite(value)) return "—";
  if (Math.abs(value) >= 100) return `₹${(value / 100).toFixed(1)} Cr`;
  return `₹${value.toFixed(1)} L`;
}

export function formatINR(value: number): string {
  if (!Number.isFinite(value)) return "—";
  if (value >= 1e7) return `₹${(value / 1e7).toFixed(2)} Cr`;
  if (value >= 1e5) return `₹${(value / 1e5).toFixed(2)} L`;
  return `₹${value.toLocaleString("en-IN")}`;
}

export function formatCompact(value: number): string {
  if (!Number.isFinite(value)) return "—";
  if (Math.abs(value) >= 1e5) return `₹${(value / 1e5).toFixed(1)}L`;
  if (Math.abs(value) >= 1000) return `₹${(value / 1000).toFixed(0)}K`;
  return `₹${Math.round(value)}`;
}

export function daysWord(n: number): string {
  return n === 1 ? "day" : "days";
}

/** Indian digit grouping with exactly 2 decimals, e.g. ₹5,640.41 / ₹30,225.00. */
export function formatINRExact(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return (
    "₹" +
    value.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })
  );
}

/**
 * MSMED Act Section 16 — compound (monthly rest) interest at 3× the RBI bank
 * rate on amounts unpaid beyond the 45-day appointed-day limit. Mirrors the
 * backend `interest_43bh` so the calculator is instant and offline.
 */
export function interest43bh(
  principal: number,
  daysOverdue: number,
  bankRate = 0.06,
  limitDays = 45,
): number {
  if (principal <= 0) return 0;
  const effectiveDays = Math.max(0, daysOverdue - limitDays);
  if (effectiveDays === 0) return 0;
  const monthlyRate = (3 * bankRate) / 12;
  const months = effectiveDays / 30;
  return principal * (Math.pow(1 + monthlyRate, months) - 1);
}

export function humanFeature(name: string): string {
  const map: Record<string, string> = {
    inflow_mean: "Average monthly inflow",
    inflow_cv: "Inflow variability",
    inflow_trend_slope: "Inflow trend",
    overdue_ratio: "Overdue receivables",
    weighted_dso: "Days-sales-outstanding",
    gst_avg_filing_delay: "GST filing delay",
    gst_declared_ratio: "GST vs bank credits",
    epfo_cv: "Payroll variability",
    bounces: "Cheque bounces",
    momentum: "3-month momentum",
  };
  return map[name] ?? name;
}
