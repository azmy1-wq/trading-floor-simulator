import { Nfc, Snowflake } from "lucide-react";
import { useRef } from "react";
import { BRAND } from "../../brand";
import type { CardSecrets, DemoCard } from "./api";
import "../../styles/card.css";

/** The drawing of the card. It leans towards the pointer. */
export function VirtualCard({ card, secrets }: {
  card: Pick<DemoCard, "holder" | "last_digits" | "expires" | "tier" | "level" | "is_frozen" | "is_contactless">;
  secrets?: CardSecrets | null;
}) {
  const element = useRef<HTMLDivElement>(null);
  const lean = (x: number, y: number) => {
    element.current?.style.setProperty("--lean-x", `${x}deg`);
    element.current?.style.setProperty("--lean-y", `${y}deg`);
  };
  return (
    <div className="plastic-box">
      <div
        ref={element} className={`plastic plastic-${card.level}${card.is_frozen ? " plastic-frozen" : ""}`} role="group" aria-label="Your demo card"
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          lean(((event.clientX - box.left) / box.width - 0.5) * 12, (0.5 - (event.clientY - box.top) / box.height) * 9);
        }}
        onPointerLeave={() => lean(0, 0)}
      >
        <div className="plastic-line">
          <strong>{BRAND.name}</strong>
          <span className="plastic-tier">{card.tier}</span>
        </div>
        <div className="plastic-line plastic-chip-line">
          <span className="plastic-chip" aria-hidden="true" />
          {card.is_contactless && <span className="plastic-tap"><Nfc size={24} aria-label="Contactless payments are on" /></span>}
        </div>
        <div className="plastic-number">{secrets?.number.replace(/(.{4})(?=.)/g, "$1 ") ?? `•••• •••• •••• ${card.last_digits}`}</div>
        <div className="plastic-line plastic-foot">
          <span><small>Holder</small>{card.holder}</span>
          <span><small>Expires</small>{card.expires}</span>
          <span><small>Code</small>{secrets?.security_code ?? "•••"}</span>
          <b className="plastic-demo">DEMO</b>
        </div>
        {card.is_frozen && <div className="plastic-ice"><Snowflake size={30} aria-hidden="true" /> Frozen</div>}
      </div>
    </div>
  );
}
