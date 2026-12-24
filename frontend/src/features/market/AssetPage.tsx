import { useState } from "react";
import { Link, useParams } from "react-router";
import { Failure, Loading, Page, Segments } from "../../lib/ui";
import { Forecast } from "../ai/Forecast";
import { useAuth } from "../auth/AuthContext";
import { AssetAnalysis } from "../analysis/AssetAnalysis";
import { ArticleList } from "../news/ArticleList";
import { WatchButton } from "../watchlist/WatchButton";
import { useAssetDetails, useMarket, type AssetDetails, type Bar, type Quote } from "./api";
import { Change, ClockBanner, formatDate, formatPrice, SimulatedNotice, Source } from "./format";
import { PriceChart, useHistory } from "./PriceChart";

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
      <dl className="facts panel">
        <div><dt>Issuer</dt><dd>{bond.issuer}</dd></div>
        <div><dt>Coupon</dt><dd>{(bond.coupon_rate * 100).toFixed(2)}% a year, paid {bond.coupon_frequency} times</dd></div>
        <div><dt>Maturity</dt><dd>{formatDate(bond.maturity_date)}</dd></div>
        <div><dt>Modified duration</dt><dd>{bond.modified_duration?.toFixed(2) ?? "n/a"}</dd></div>
      </dl>
    </>
  );
}

function LastDays({ quote, marketTime }: { quote: Quote; marketTime: string }) {
  const { bars } = useHistory(quote, quote.symbol, 31, marketTime);
  const price = (value: number) => formatPrice(value, quote.asset_class);
  return (
    <details>
      <summary>The last days as a table</summary>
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
            {bars.toReversed().map((bar: Bar) => (
              <tr key={bar.date}>
                <th scope="row">{formatDate(bar.date)}{bar.date === marketTime.slice(0, 10) && " (now)"}</th>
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
  );
}

/** Name, price and change of an asset, at the top of the pages about it. */
export function Instrument({ quote, children }: { quote: Quote; children?: React.ReactNode }) {
  return (
    <div className="instrument" data-guide="instrument">
      <h1>{quote.name} <small>{quote.symbol}</small></h1>
      <span className="price" data-testid="price">{formatPrice(quote.price, quote.asset_class)}</span>
      <span>{quote.is_trading ? <Change value={quote.change_percent} /> : "Closed today"} <span className="muted">USD per {quote.unit}</span></span>
      {children && <div className="actions">{children}</div>}
    </div>
  );
}

type View = "overview" | "analysis" | "ai" | "news";

export function AssetPage() {
  const symbol = (useParams().symbol ?? "").toUpperCase();
  const { can } = useAuth();
  const [view, setView] = useState<View>("overview");
  const market = useMarket();
  const clock = market.data?.clock;
  const marketDate = clock?.market_time.slice(0, 10);
  const details = useAssetDetails(symbol, marketDate);
  const quote = market.data?.quotes.find((item) => item.symbol === symbol);

  if (market.isPending || details.isPending) return <Loading label={`Loading ${symbol}…`} />;
  if (!quote || !clock || !details.data) {
    return (
      <Page title={symbol}>
        <Failure error={market.error ?? details.error ?? new Error("This asset is not available.")} />
        <Link to="/market">Back to the markets</Link>
      </Page>
    );
  }

  const isBond = quote.asset_class === "bond";
  const price = (value: number | null) => (value === null ? "n/a" : formatPrice(value, quote.asset_class));
  const views: { id: View; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "analysis", label: "Analysis" },
    ...(isBond ? [] : [{ id: "ai" as const, label: "AI prediction" }, { id: "news" as const, label: "News" }]),
  ];
  return (
    <section>
      <Instrument quote={quote}>
        <WatchButton symbol={symbol} text />
        {can("trading.use") && (
          <>
            <Link className="button buy" to={`/trade/${symbol}?side=buy`}>Buy</Link>
            <Link className="button sell" to={`/trade/${symbol}?side=sell`}>Sell</Link>
          </>
        )}
      </Instrument>
      <SimulatedNotice quotes={[quote]} />
      <div className="grid">
        <div className="panel span-8"><PriceChart quote={quote} marketTime={clock.market_time} /></div>
        <section className="panel span-4" aria-label="Key figures">
          <header><h2>Key figures</h2></header>
          <dl className="lines">
            <div><dt>Previous close</dt><dd>{price(quote.previous_close)}</dd></div>
            <div><dt>Open</dt><dd>{price(quote.day_open)}</dd></div>
            <div><dt>Highest today</dt><dd>{price(quote.day_high)}</dd></div>
            <div><dt>Lowest today</dt><dd>{price(quote.day_low)}</dd></div>
            <div><dt>Sector</dt><dd>{quote.sector ?? "None"}</dd></div>
            <div><dt>Quoted in</dt><dd>{quote.currency} per {quote.unit}</dd></div>
            <div><dt>Source</dt><dd><Source value={quote.source} /></dd></div>
          </dl>
          <ClockBanner clock={clock} />
        </section>
      </div>
      <div className="spaced"><Segments label="About this asset" options={views} value={view} onChange={setView} /></div>
      {view === "overview" && (
        <>
          {details.data.bond && <Bond bond={details.data.bond} />}
          <Accounts accounts={details.data.accounts} />
          <LastDays quote={quote} marketTime={clock.market_time} />
        </>
      )}
      {view === "analysis" && <AssetAnalysis quote={quote} marketTime={clock.market_time} />}
      {view === "ai" && <Forecast symbol={symbol} marketDate={marketDate} />}
      {view === "news" && <ArticleList symbol={symbol} />}
    </section>
  );
}
