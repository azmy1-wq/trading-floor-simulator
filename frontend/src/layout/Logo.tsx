/** Three rising columns on a floor line: the mark of the application. */
export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <span className="logo">
      <svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">
        <rect width="32" height="32" rx="7" fill="#2f6fe4" />
        <path d="M6 25.500h20" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
        <path d="M10 21v-6M16 21V11M22 21V6.500" stroke="#fff" strokeWidth="4" />
      </svg>
      <span className={compact ? "hidden" : undefined}>Trading Floor <small>Simulator</small></span>
    </span>
  );
}
