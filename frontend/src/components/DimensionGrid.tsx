import type { HealthCard } from "../api/types";
import { DimensionCard } from "./DimensionCard";

const ORDER = [
  "cashflow_vitality",
  "receivables_stress",
  "gst_discipline",
  "payroll_stability",
  "trajectory",
  "stress_probability",
];

interface Props {
  healthcard: HealthCard;
}

export function DimensionGrid({ healthcard }: Props) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
      {ORDER.filter((k) => healthcard.dimensions[k]).map((k) => (
        <DimensionCard
          key={k}
          name={k}
          dim={healthcard.dimensions[k]}
          drivers={healthcard.top_drivers}
        />
      ))}
    </div>
  );
}
