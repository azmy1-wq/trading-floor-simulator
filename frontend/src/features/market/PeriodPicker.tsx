const PERIODS = [
  { days: 31, label: "1 month" },
  { days: 182, label: "6 months" },
  { days: 365, label: "1 year" },
  { days: 1826, label: "5 years" },
];

export function PeriodPicker({ value, onChange }: { value: number; onChange: (days: number) => void }) {
  return (
    <div className="actions" role="group" aria-label="Period">
      {PERIODS.map(({ days, label }) => (
        <button key={days} type="button" className="secondary" aria-pressed={days === value} onClick={() => onChange(days)}>
          {label}
        </button>
      ))}
    </div>
  );
}
