import type { TraderName } from "./api";

const Eyes = ({ y, gap }: { y: number; gap: number }) => (
  <>
    {[50 - gap, 50 + gap].map((x) => (
      <g key={x}><circle cx={x} cy={y} r="7" fill="#fff" /><circle cx={x + 1} cy={y + 1} r="4" fill="#14171b" /></g>
    ))}
  </>
);
const Suit = () => (
  <>
    <path d="M14 100q4-24 36-24t36 24z" fill="#26364f" />
    <path d="M39 76l11 14 11-14z" fill="#fff" />
    <path d="M47 82h6l3 18H44z" fill="#e0364c" />
  </>
);

/** The coach. On markets, the bull is the sign of rising prices. */
export function Toro({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true">
      <Suit />
      <path d="M24 30Q4 28 6 6q8 14 26 14zM76 30Q96 28 94 6q-8 14-26 14z" fill="#d9c49a" />
      <path d="M12 38q12-6 16 2l-4 10zM88 38q-12-6-16 2l4 10z" fill="#7a431d" />
      <path d="M26 24q24-14 48 0l-4 40q-20 18-40 0z" fill="#a35d2b" />
      <ellipse cx="50" cy="63" rx="21" ry="14" fill="#e9b98f" />
      <circle cx="42" cy="61" r="3.4" fill="#5b2f12" /><circle cx="58" cy="61" r="3.4" fill="#5b2f12" />
      <path d="M42 69q8 6 16 0" stroke="#5b2f12" strokeWidth="2.5" fill="none" />
      <path d="M38 20q12-14 24 0l-6 8H44z" fill="#5b2f12" />
      <Eyes y={41} gap={12} />
    </svg>
  );
}

const FACES: Record<TraderName, React.ReactNode> = {
  fox: (
    <>
      <path d="M18 12l20 14h24l20-14-2 36-30 30-30-30z" fill="#f0762b" />
      <path d="M20 46l30 8 30-8-30 32z" fill="#fff" />
      <circle cx="50" cy="73" r="5" fill="#14171b" />
      <Eyes y={44} gap={14} />
    </>
  ),
  owl: (
    <>
      <path d="M22 14l14 8h28l14-8v38q0 26-28 26T22 52z" fill="#6f7fd1" />
      <circle cx="37" cy="42" r="15" fill="#dfe4ff" /><circle cx="63" cy="42" r="15" fill="#dfe4ff" />
      <path d="M44 52h12l-6 12z" fill="#f7a600" />
      <Eyes y={42} gap={13} />
    </>
  ),
  panda: (
    <>
      <circle cx="24" cy="20" r="12" fill="#4a505a" /><circle cx="76" cy="20" r="12" fill="#4a505a" />
      <ellipse cx="50" cy="45" rx="33" ry="32" fill="#fff" />
      <ellipse cx="35" cy="44" rx="11" ry="13" fill="#22262d" /><ellipse cx="65" cy="44" rx="11" ry="13" fill="#22262d" />
      <ellipse cx="50" cy="58" rx="6" ry="4" fill="#22262d" />
      <Eyes y={43} gap={14} />
    </>
  ),
};

export function Trader({ name, className }: { name: TraderName; className?: string }) {
  return <svg className={className} viewBox="0 0 100 100" aria-hidden="true"><Suit />{FACES[name]}</svg>;
}

export function Medal({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true">
      <path d="M30 4h16l8 34H40zM70 4H54l-8 34h14z" fill="#e0364c" />
      <circle cx="50" cy="64" r="31" fill="#f7a600" /><circle cx="50" cy="64" r="24" fill="#ffd36b" />
      <path d="M36 72l9-10 7 6 12-15" stroke="#7a4d00" strokeWidth="5" fill="none" />
    </svg>
  );
}

const COINS = [[30, 68], [44, 68], [58, 68], [70, 68], [37, 58], [51, 58], [64, 58], [44, 48], [57, 48]] as const;

export function Safe({ isOpen }: { isOpen: boolean }) {
  return (
    <svg viewBox="0 0 100 100" aria-hidden="true">
      <rect x="8" y="10" width="84" height="76" rx="8" fill="#3b4452" />
      <rect x="16" y="18" width="68" height="60" rx="4" fill={isOpen ? "#1a1204" : "#566274"} />
      {isOpen ? (
        <g fill="#ffc84a" stroke="#a66f00" strokeWidth="1.5">{COINS.map(([x, y]) => <ellipse key={`${x} ${y}`} cx={x} cy={y} rx="9" ry="6" />)}</g>
      ) : (
        <><circle cx="50" cy="48" r="17" fill="#2b3240" stroke="#f7a600" strokeWidth="4" /><path d="M50 34v28M36 48h28" stroke="#f7a600" strokeWidth="4" /></>
      )}
      <path d="M16 86h12v6H16zM72 86h12v6H72z" fill="#2b3240" />
    </svg>
  );
}
