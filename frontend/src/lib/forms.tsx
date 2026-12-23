import { Eye, EyeOff } from "lucide-react";
import { useId, useState, type ComponentProps, type ReactNode } from "react";

interface FieldProps {
  label: string;
  hint?: string;
  /** What is wrong with the value. Replaces the hint. */
  error?: string;
}

/** What the browser reads with the field, and shows under it. */
function Note({ id, error, hint }: Pick<FieldProps, "error" | "hint"> & { id: string }) {
  if (error) return <small id={id} className="field-error">{error}</small>;
  return hint ? <small id={id} className="muted">{hint}</small> : null;
}

export function Field({ label, hint, error, ...input }: FieldProps & ComponentProps<"input">) {
  const id = useId();
  return (
    <div className="field">
      <span><label htmlFor={id}>{label}</label></span>
      <input {...input} id={id} aria-invalid={error ? true : undefined} aria-describedby={error || hint ? `${id}-note` : undefined} />
      <Note id={`${id}-note`} error={error} hint={hint} />
    </div>
  );
}

export function PasswordField({ label, hint, error, ...input }: FieldProps & ComponentProps<"input">) {
  const [shown, setShown] = useState(false);
  const id = useId();
  return (
    <div className="field">
      <span><label htmlFor={id}>{label}</label></span>
      <span className="password">
        <input
          {...input} id={id} type={shown ? "text" : "password"}
          aria-invalid={error ? true : undefined} aria-describedby={error || hint ? `${id}-note` : undefined}
        />
        <button type="button" className="ghost icon" aria-label={shown ? "Hide the password" : "Show the password"} onClick={() => setShown(!shown)}>
          {shown ? <EyeOff size={17} /> : <Eye size={17} />}
        </button>
      </span>
      <Note id={`${id}-note`} error={error} hint={hint} />
    </div>
  );
}

export const LEVELS = [
  { id: "beginner", label: "Beginner", detail: "New to markets. Start with the basics." },
  { id: "intermediate", label: "Intermediate", detail: "You know orders, shares and diversification." },
  { id: "advanced", label: "Advanced", detail: "You are at ease with risk measures and models." },
] as const;

export const INTERESTS = [
  { id: "stocks", label: "Stocks" },
  { id: "bonds", label: "Bonds" },
  { id: "forex", label: "Forex" },
  { id: "commodities", label: "Commodities" },
  { id: "portfolio_management", label: "Portfolio management" },
] as const;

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
