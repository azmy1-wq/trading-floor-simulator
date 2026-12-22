import type { AssetClass, Clock, Quote } from "./api";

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

/** Calendar dates have no time zone: they must not shift by one day. */
export function formatDate(value: string): string {
  return new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString("en-GB", {
    day: "numeric", month: "short", year: "numeric",
  });
}

const STATUS = {
  running: "Running",
  paused: "Paused",
  finished: "Finished: all stored days were played",
};

export function ClockBanner({ clock }: { clock: Clock }) {
  return (
    <p className="clock">
      <strong>{formatDate(clock.market_time)}, {clock.market_time.slice(11, 16)}</strong> New York time.{" "}
      <span className="muted">Market replay: past prices played as if they were live. {STATUS[clock.status]}.</span>
    </p>
  );
}

export function SimulatedNotice({ quotes }: { quotes: Pick<Quote, "source">[] }) {
  if (!quotes.some((quote) => quote.source === "simulated")) return null;
  return (
    <p className="notice">
      Prices marked “Simulated” are invented, because the real ones could not be downloaded. The next
      successful import replaces them.
    </p>
  );
}
