/** The pieces that every page is made of. Their look is in `styles/`. */
import { useEffect, useRef, useState, type ReactNode } from "react";

export function Page({ title, description, actions, children }: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="page">
      <div className="page-title">
        <div>
          <h1>{title}</h1>
          {description && <div className="muted">{description}</div>}
        </div>
        {actions && <div className="actions">{actions}</div>}
      </div>
      {children}
    </section>
  );
}

export function Panel({ title, actions, className = "", guide, children }: {
  title: string;
  /** Name given to the interactive guide. */
  guide?: string;
  actions?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={`panel ${className}`} aria-label={title} data-guide={guide}>
      <header>
        <h2>{title}</h2>
        {actions}
      </header>
      {children}
    </section>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="loading" role="status">
      <span aria-hidden="true" /><span aria-hidden="true" /><span aria-hidden="true" />
      <small className="hidden">{label}</small>
    </div>
  );
}

/** Nothing to show yet: says why, and what to do. */
export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <strong>{title}</strong>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

/** A failed request, with a way to try again. */
export function Failure({ error, onRetry }: { error: Error | null; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div className="empty" role="alert">
      <strong className="message-bad">{error.message}</strong>
      {onRetry && <button type="button" className="secondary" onClick={onRetry}>Try again</button>}
    </div>
  );
}

/** Figures side by side. */
export function Stats({ items }: { items: { label: string; value: ReactNode; note?: ReactNode; main?: boolean; guide?: string }[] }) {
  return (
    <dl className="stats">
      {items.map(({ label, value, note, main, guide }) => (
        <div key={label} data-guide={guide} className={main ? "main" : undefined}>
          <dt>{label}</dt>
          <dd>{value}{note && <small>{note}</small>}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Segments<T extends string | number>({ label, options, value, onChange, guide }: {
  label: string;
  options: readonly { id: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  /** Start of the names given to the interactive guide. */
  guide?: string;
}) {
  return (
    <div className="segments" role="group" aria-label={label}>
      {options.map((option) => (
        <button key={option.id} type="button" data-guide={guide && `${guide}-${option.id}`} aria-pressed={option.id === value} onClick={() => onChange(option.id)}>
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** A window over the page. Escape and a click outside close it. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const element = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = element.current;
    // The browser used by the tests has no modal windows.
    if (dialog?.showModal) dialog.showModal();
    else dialog?.setAttribute("open", "");
  }, []);
  return (
    <dialog
      ref={element} aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onMouseDown={(event) => {
        if (event.target === element.current) onClose();
      }}
    >
      <div>
        <h2>{title}</h2>
        {children}
      </div>
    </dialog>
  );
}

/** What a tool is for, what it reads, what it answers, how far to trust it. */
export function About({ items }: { items: { title: string; text: ReactNode }[] }) {
  return (
    <dl className="about">
      {items.map(({ title, text }) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}
    </dl>
  );
}

/** For an action that cannot be undone: a window says what will happen before anything is sent. */
export function ConfirmButton({ label, name, question, children, disabled, onConfirm }: {
  label: string;
  /** Full name for screen readers, for example "Delete Recession". */
  name?: string;
  question: string;
  /** What happens if the user confirms. */
  children: ReactNode;
  disabled?: boolean;
  onConfirm: () => void;
}) {
  const [asked, setAsked] = useState(false);
  return (
    <>
      <button type="button" className="secondary" aria-label={name} disabled={disabled} onClick={() => setAsked(true)}>{label}</button>
      {asked && (
        <Dialog title={question} onClose={() => setAsked(false)}>
          <p>{children}</p>
          <div className="actions">
            <button type="button" className="secondary" onClick={() => setAsked(false)}>Cancel</button>
            <button
              type="button" className="danger"
              onClick={() => {
                setAsked(false);
                onConfirm();
              }}
            >
              {label}
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}
