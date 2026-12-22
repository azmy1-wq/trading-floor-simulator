import type { ReactNode } from "react";
import { NavLink } from "react-router";

export function ContentFrame({ children }: { children: ReactNode }) {
  return (
    <section>
      <h1>Learning content</h1>
      <nav aria-label="Learning content">
        <NavLink to="/admin/learning" end>Courses</NavLink>
        <NavLink to="/admin/learning/scenarios">Market scenarios</NavLink>
        <NavLink to="/admin/learning/challenges">Challenges</NavLink>
      </nav>
      {children}
    </section>
  );
}

export function Area({ label, hint, value, rows = 3, onChange }: {
  label: string;
  hint?: string;
  value: string;
  rows?: number;
  onChange: (value: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <textarea rows={rows} required value={value} onChange={(event) => onChange(event.target.value)} />
      {hint && <small className="muted">{hint}</small>}
    </label>
  );
}
