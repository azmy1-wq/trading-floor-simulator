import type { ComponentProps, ReactNode } from "react";

export function Field({ label, hint, ...input }: { label: string; hint?: string } & ComponentProps<"input">) {
  return (
    <label className="field">
      <span>{label}</span>
      <input {...input} />
      {hint && <small className="muted">{hint}</small>}
    </label>
  );
}

export function LevelField({ defaultValue = "beginner" }: { defaultValue?: string }) {
  return (
    <label className="field">
      <span>Trading experience</span>
      <select name="experience_level" defaultValue={defaultValue}>
        <option value="beginner">Beginner</option>
        <option value="professional">Professional</option>
      </select>
    </label>
  );
}

export function FormMessage({ error, success }: { error?: Error | null; success?: ReactNode }) {
  if (error) return <p role="alert" className="message message-bad">{error.message}</p>;
  if (success) return <p role="status" className="message message-good">{success}</p>;
  return null;
}

/** Text of a form field, by name. */
export function text(form: FormData, name: string): string {
  const value = form.get(name);
  return typeof value === "string" ? value : "";
}
