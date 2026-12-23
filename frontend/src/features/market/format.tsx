import { formatDate } from "../../lib/dates";
import { useMarket, type AssetClass, type Clock, type Quote } from "./api";

export { formatDate };

export const CLASSES: { id: AssetClass; title: string }[] = [
  { id: "stock", title: "Shares" },
  { id: "bond", title: "Bonds" },
  { id: "commodity", title: "Commodities" },
  { id: "currency", title: "Currencies" },
];

const SOURCES: Record<string, string> = {
  yahoo: "Yahoo Finance",
  fred: "FRED",
  calculated: "Calculated from US yields",
  simulated: "Simulated",
};

export function Source({ value }: { value: string | null }) {
  if (value === "simulated") return <span className="badge badge-warn">Simulated</span>;
  return <>{value ? (SOURCES[value] ?? value) : "None"}</>;
}

export function decimals(assetClass: AssetClass): number {
  return assetClass === "currency" ? 4 : 2;
}

export function formatPrice(value: number, assetClass: AssetClass): string {
  const digits = decimals(assetClass);
  return value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** The arrow and the sign carry the direction, so the colour is never alone. */
export function Change({ value }: { value: number | null }) {
  if (value === null) return <>n/a</>;
  const text = `${Math.abs(value).toFixed(2)}%`;
  if (text === "0.00%") return <>{text}</>;
  return value > 0 ? <span className="up">▲ +{text}</span> : <span className="down">▼ −{text}</span>;
}

const STATUS = {
  running: "Running",
  paused: "Paused",
  finished: "Finished: all stored days were played, so prices no longer move",
};

export const hasSimulated = (quotes: Pick<Quote, "source">[] | undefined) =>
  quotes?.some(({ source }) => source === "simulated") ?? false;

export function ClockBanner({ clock }: { clock: Clock }) {
  const { data } = useMarket();
  return (
    <p className="muted message">
      Market replay at {formatDate(clock.market_time)}, {clock.market_time.slice(11, 16)} New York time: past prices, not real-time
      quotes. {STATUS[clock.status]}.{hasSimulated(data?.quotes) && <> <span className="badge badge-warn">Simulated prices</span></>}
    </p>
  );
}

export function SimulatedNotice({ quotes }: { quotes: Pick<Quote, "source">[] }) {
  if (!hasSimulated(quotes)) return null;
  return (
    <p className="notice">
      Prices marked “Simulated” are invented, because the real ones could not be downloaded. The next
      successful import replaces them.
    </p>
  );
}
