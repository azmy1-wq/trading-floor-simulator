import type { ReactNode } from "react";
import { Page } from "../../lib/ui";

export function ContentFrame({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Page title={title} description="What users find in Education. Changes are recorded in the audit log.">{children}</Page>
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
