import { useEffect, useRef, useState, type ReactNode } from "react";
import { useLocation } from "react-router";

/** A button that opens a small panel. Escape, a click outside or a new page closes it. */
export function Menu({ label, button, className = "", onOpen, children }: {
  label: string;
  button: ReactNode;
  className?: string;
  onOpen?: () => void;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const press = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const key = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      trigger.current?.focus();
    };
    document.addEventListener("pointerdown", press);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("pointerdown", press);
      document.removeEventListener("keydown", key);
    };
  }, [open]);

  return (
    <div className="menu" ref={root}>
      <button
        ref={trigger} type="button" className={`ghost ${className}`} aria-label={label} aria-expanded={open} title={label}
        onClick={() => {
          if (!open) onOpen?.();
          setOpen(!open);
        }}
      >
        {button}
      </button>
      {open && <div className="menu-panel" role="region" aria-label={label}>{children}</div>}
    </div>
  );
}
