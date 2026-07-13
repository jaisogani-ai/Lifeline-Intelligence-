export type Status = "green" | "amber" | "red";

export function statusClass(status: Status): string {
  return {
    green: "pill-green",
    amber: "pill-amber",
    red: "pill-red",
  }[status];
}

export function runwayBand(days: number): { color: string; label: string; hex: string } {
  if (days >= 90) return { color: "text-[#059669]", label: "Healthy runway", hex: "#059669" };
  if (days >= 30) return { color: "text-[#B45309]", label: "Watch runway", hex: "#D97706" };
  return { color: "text-[#B91C1C]", label: "Critical runway", hex: "#B91C1C" };
}

export const STATUS_HEX = {
  green: "#059669",
  amber: "#D97706",
  red: "#B91C1C",
} as const;

export function fraudBadgeClass(risk: string): string {
  if (risk === "HIGH") return "pill-red animate-pulseRed";
  if (risk === "MED") return "pill-amber";
  return "pill-green";
}

export function dimensionLabel(key: string): string {
  return {
    cashflow_vitality: "Cashflow Vitality",
    receivables_stress: "Receivables Stress",
    gst_discipline: "GST Discipline",
    payroll_stability: "Payroll Stability",
    trajectory: "Trajectory",
    stress_probability: "Stress Probability",
  }[key] ?? key;
}
