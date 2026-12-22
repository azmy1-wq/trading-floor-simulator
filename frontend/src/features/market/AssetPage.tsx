import { useCallback, useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Forecast } from "../ai/Forecast";
import { useAnalysis } from "../analysis/api";
import { Fundamental } from "../analysis/Fundamental";
import { OverlayPicker, Technical, useOverlay, type Overlay } from "../analysis/Technical";
import { useAuth } from "../auth/AuthContext";
import { ArticleList } from "../news/ArticleList";
import { OrderTicket } from "../orders/OrderTicket";
import { useAssetDetails, useBars, useMarket, type AssetDetails, type Bar } from "./api";
import { Chart, closingLine } from "./Chart";
import { Change, ClockBanner, decimals, formatDate, formatPrice, SimulatedNotice, Source } from "./format";
import { PeriodPicker } from "./PeriodPicker";

const billions = (value: number | null) =>
  value === null ? "n/a" : (value / 1e9).toLocaleString("en-US", { maximumFractionDigits: 1 });

function Accounts({ accounts }: Pick<AssetDetails, "accounts">) {
  if (accounts.length === 0) return null;
  return (
    <>
      <h2>Yearly accounts</h2>
      <p className="muted">
        Billions of USD, except earnings per share. Only accounts already published on the market date;
        publication is assumed 90 days after the end of the year.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Year ended</th>
              <th scope="col" className="number">Revenue</th>
              <th scope="col" className="number">Net income</th>
              <th scope="col" className="number">Total assets</th>
              <th scope="col" className="number">Debt</th>
              <th scope="col" className="number">Equity</th>
              <th scope="col" className="number">Earnings per share</th>
              <th scope="col">Source</th>
            </tr>
          </thead>
          <tbody>
            {accounts.map((year) => (
              <tr key={year.period_end}>
                <th scope="row">{formatDate(year.period_end)}</th>
                <td className="number">{billions(year.revenue)}</td>
                <td className="number">{billions(year.net_income)}</td>
                <td className="number">{billions(year.total_assets)}</td>
                <td className="number">{billions(year.total_debt)}</td>
                <td className="number">{billions(year.equity)}</td>
                <td className="number">{year.eps?.toFixed(2) ?? "n/a"}</td>
                <td><Source value={year.source} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Bond({ bond }: { bond: NonNullable<AssetDetails["bond"]> }) {
  return (
    <>
      <h2>Bond</h2>
      <p className="muted">
        A reference bond with invented coupon and dates. Its price is calculated each day from US
        government yields, without accrued interest, for 100 of face value.
      </p>
      <dl className="facts">
        <div><dt>Issuer</dt><dd>{bond.issuer}</dd></div>
        <div><dt>Coupon</dt><dd>{(bond.coupon_rate * 100).toFixed(2)}% a year, paid {bond.coupon_frequency} times</dd></div>
        <div><dt>Maturity</dt><dd>{formatDate(bond.maturity_date)}</dd></div>
        <div><dt>Modified duration</dt><dd>{bond.modified_duration?.toFixed(2) ?? "n/a"}</dd></div>
      </dl>
    </>
  );
}

export function AssetPage() {
  const symbol = (useParams().symbol ?? "").toUpperCase();
  const [days, setDays] = useState(365);
  const [hovered, setHovered] = useState<string | null>(null);
  const { can } = useAuth();
  const market = useMarket();
  const clock = market.data?.clock;
  const marketDate = clock?.market_time.slice(0, 10);
  const details = useAssetDetails(symbol, marketDate);
  const history = useBars(symbol, days, marketDate);
  const quote = market.data?.quotes.find((item) => item.symbol === symbol);
  const analysis = useAnalysis(symbol, days, clock?.market_time);
  const [overlay, setOverlay] = useState<Overlay>("none");
  const overlayLines = useOverlay(analysis.data?.points, overlay);
  const onHover = useCallback((date: string | null) => setHovered(date), []);

  // The last bar is the current day: it follows the live price.
  const bars = useMemo<Bar[]>(() => {
    const stored = history.data ?? [];
    if (!quote?.is_trading || !marketDate) return stored;
    return [
      ...stored.filter((bar) => bar.date < marketDate),
      { date: marketDate, open: quote.day_open, high: quote.day_high, low: quote.day_low, close: quote.price, volume: null },
    ];
  }, [history.data, quote, marketDate]);

  const isBond = quote?.asset_class === "bond";
  // A bond has one calculated price a day, so a line shows it better than candles.
  const lines = useMemo(() => (isBond ? [...overlayLines, closingLine(bars)] : overlayLines), [isBond, bars, overlayLines]);

  if (market.isPending || details.isPending) return <p role="status">Loading {symbol}…</p>;
  if (!quote || !clock || !details.data) {
    return (
      <section>
        <h1>{symbol}</h1>
        <FormMessage error={market.error ?? details.error ?? new Error("This asset is not available.")} />
        <Link to="/market">Back to the market</Link>
      </section>
    );
  }

  const price = (value: number) => formatPrice(value, quote.asset_class);
  const period = history.data && !history.isPlaceholderData ? `${symbol} ${days}` : null;
  const points = analysis.data?.points ?? [];
  const shown = bars.find((bar) => bar.date === hovered) ?? bars.at(-1);
  return (
    <section>
      <Link to="/market">Market</Link>
      <h1>{quote.name} <span className="muted">{symbol}</span></h1>
      <p className="quote">
        <strong data-testid="price">{price(quote.price)}</strong> USD per {quote.unit}{" "}
        {quote.is_trading ? <Change value={quote.change_percent} /> : "Closed today"}
      </p>
      <ClockBanner clock={clock} />
      <SimulatedNotice quotes={[quote]} />
      <PeriodPicker value={days} onChange={setDays} />
      <FormMessage error={history.error ?? analysis.error} />
      <OverlayPicker
        value={overlay} onChange={setOverlay} quote={quote}
        point={points.find(({ date }) => date === shown?.date) ?? points.at(-1)}
      />
      {shown && (
        <p className="legend">
          {formatDate(shown.date)}
          {!isBond && <>: open {price(shown.open)}, high {price(shown.high)}, low {price(shown.low)}</>}
          , {shown.date === marketDate ? "now" : "close"} {price(shown.close)}
        </p>
      )}
      <Chart
        label={`Daily prices of ${quote.name}`}
        candles={isBond ? undefined : bars}
        lines={lines}
        digits={decimals(quote.asset_class)}
        height={380}
        period={period}
        onHover={onHover}
      />
      <p className="muted">
        {!isBond && "Blue: closed above the open. Red: closed below. "}Source: <Source value={quote.source} />
      </p>
      <details>
        <summary>Last 20 days as a table</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col" className="number">Open</th>
                <th scope="col" className="number">High</th>
                <th scope="col" className="number">Low</th>
                <th scope="col" className="number">Close</th>
                <th scope="col" className="number">Volume</th>
              </tr>
            </thead>
            <tbody>
              {bars.slice(-20).reverse().map((bar) => (
                <tr key={bar.date}>
                  <th scope="row">{formatDate(bar.date)}{bar.date === marketDate && " (now)"}</th>
                  <td className="number">{price(bar.open)}</td>
                  <td className="number">{price(bar.high)}</td>
                  <td className="number">{price(bar.low)}</td>
                  <td className="number">{price(bar.close)}</td>
                  <td className="number">{bar.volume?.toLocaleString("en-US") ?? "n/a"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {can("trading.use") && <OrderTicket quote={quote} marketTime={clock.market_time} />}
      <Technical points={points} quote={quote} period={analysis.isPlaceholderData ? null : `${symbol} ${days}`} />
      {analysis.data?.ratios && <Fundamental ratios={analysis.data.ratios} />}
      {!isBond && <Forecast symbol={symbol} marketDate={marketDate} />}
      {details.data.bond && <Bond bond={details.data.bond} />}
      <Accounts accounts={details.data.accounts} />
      {quote.asset_class !== "bond" && (
        <>
          <h2>News</h2>
          <ArticleList symbol={symbol} />
        </>
      )}
    </section>
  );
}
