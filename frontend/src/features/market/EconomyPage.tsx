import { useState } from "react";
import { FormMessage } from "../../lib/forms";
import { useEconomy, type Series } from "./api";
import { Chart } from "./Chart";
import { formatDate, Source } from "./format";
import { PeriodPicker } from "./PeriodPicker";

function SeriesCard({ series, period }: { series: Series; period: string | null }) {
  const last = series.observations.at(-1);
  const bars = series.observations.map(({ date, value }) => ({
    date, open: value, high: value, low: value, close: value, volume: null,
  }));
  return (
    <article className="card">
      <h2>{series.name}</h2>
      {last ? (
        <p>
          <strong>{last.value.toLocaleString("en-US", { maximumFractionDigits: 2 })}</strong> {series.unit}{" "}
          <span className="muted">on {formatDate(last.date)}</span>
        </p>
      ) : (
        <p className="muted">No value in this period.</p>
      )}
      <Chart label={series.name} bars={bars} kind="line" digits={2} height={170} period={period} logo={false} />
      <p className="muted">Source: <Source value={series.source} /> ({series.code})</p>
    </article>
  );
}

export function EconomyPage() {
  const [days, setDays] = useState(1826);
  const { data, error, isPending, isPlaceholderData } = useEconomy(days);

  if (isPending) return <p role="status">Loading economic data…</p>;
  if (!data) return <FormMessage error={error} />;

  return (
    <section>
      <h1>Economy</h1>
      <p className="muted">
        US figures already published on the market date. Later revisions of the figures are included.
      </p>
      <PeriodPicker value={days} onChange={setDays} />
      {data.length === 0 && <p role="status">The first data import is in progress.</p>}
      <div className="cards">
        {data.map((series) => <SeriesCard key={series.code} series={series} period={isPlaceholderData ? null : String(days)} />)}
      </div>
      <p className="muted">Charts: <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">TradingView</a> Lightweight Charts.</p>
    </section>
  );
}
