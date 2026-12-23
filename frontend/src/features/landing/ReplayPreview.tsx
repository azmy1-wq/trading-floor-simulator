import { useMemo } from "react";
import { Link } from "react-router";
import { Empty, Failure, Loading } from "../../lib/ui";
import { usePublicBars, usePublicMarket, type Quote } from "../market/api";
import { Chart, closingLine } from "../market/Chart";
import { Change, decimals, formatDate, formatPrice } from "../market/format";

/** The replay as visitors see it: one chart, and the state of the clock. Nothing is invented for the page. */
export function ReplayPreview({ symbol = "SPY", height = 230 }: { symbol?: string; height?: number }) {
  const market = usePublicMarket();
  const clock = market.data?.clock;
  const quote = market.data?.quotes.find((item) => item.symbol === symbol) ?? market.data?.quotes[0];
  const bars = usePublicBars(quote?.symbol, 365, clock?.market_time.slice(0, 10));
  const lines = useMemo(() => [closingLine(bars.data ?? [])], [bars.data]);

  if (market.isPending) return <div className="panel"><Loading /></div>;
  if (!market.data) return <div className="panel"><Failure error={market.error} onRetry={() => void market.refetch()} /></div>;
  if (!quote || !clock) {
    return <div className="panel"><Empty title="Prices are being imported">This takes one to three minutes at the first start.</Empty></div>;
  }
  return (
    <div className="panel">
      <Headline quote={quote} />
      <Chart
        label={`One year of ${quote.name}`} lines={lines} area digits={decimals(quote.asset_class)} height={height}
        logo={false} period={bars.data ? quote.symbol : null}
      />
      <p className="muted message caption">
        Market replay, {formatDate(clock.market_time)} at {clock.market_time.slice(11, 16)}: {quote.source === "simulated" ? "invented prices, because the real ones could not be downloaded" : "past prices, not real-time quotes"}.{" "}
        <Link to={`/explore/${quote.symbol}`}>Open the chart</Link>
      </p>
    </div>
  );
}

function Headline({ quote }: { quote: Quote }) {
  return (
    <div className="between">
      <span className="asset-name"><strong>{quote.name}</strong><small>{quote.symbol}</small></span>
      <span className="number"><strong>{formatPrice(quote.price, quote.asset_class)}</strong><small><Change value={quote.change_percent} /></small></span>
    </div>
  );
}
