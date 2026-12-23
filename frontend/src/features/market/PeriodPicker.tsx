import { Segments } from "../../lib/ui";

/** Calendar days. One day shows the steps of the last session. */
export const PERIODS = [
  { id: 1, label: "1D" },
  { id: 7, label: "1W" },
  { id: 31, label: "1M" },
  { id: 92, label: "3M" },
  { id: 182, label: "6M" },
  { id: 365, label: "1Y" },
  { id: 2500, label: "All" },
] as const;

export function PeriodPicker({ value, onChange, intraday = true }: {
  value: number;
  onChange: (days: number) => void;
  /** Some data only exists by day. */
  intraday?: boolean;
}) {
  const options = intraday ? PERIODS : PERIODS.filter(({ id }) => id !== 1);
  return <Segments label="Period" options={options} value={value as (typeof PERIODS)[number]["id"]} onChange={onChange} />;
}
