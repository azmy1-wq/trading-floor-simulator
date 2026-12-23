import { useMemo } from "react";
import { Link } from "react-router";
import { Empty, Failure, Loading, Page } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { WatchButton } from "../watchlist/WatchButton";
import { useMarket, type AssetClass, type Market } from "./api";
import { Change, ClockBanner, SimulatedNotice } from "./format";
import { QuoteTable } from "./QuoteTable";

const INTERESTS: Record<string, AssetClass> = { stocks: "stock", bonds: "bond", forex: "currency", commodities: "commodity" };

/** The day in four figures, counted from the quotes. */
export function Breadth({ market }: { market: Market }) {
  const trading = market.quotes.filter((quote) => quote.is_trading && quote.change_percent !== null);
  const sorted = trading.toSorted((a, b) => (b.change_percent ?? 0) - (a.change_percent ?? 0));
  const [best, worst] = [sorted[0], sorted.at(-1)];
  const index = market.quotes.find(({ symbol }) => symbol === "SPY");
  const rising = trading.filter(({ change_percent: change }) => (change ?? 0) > 0).length;
  return (
    <dl className="stats spaced-below">
      {index && <div><dt>S&amp;P 500 fund (SPY)</dt><dd><Change value={index.change_percent} /></dd></div>}
      <div><dt>Rising today</dt><dd>{rising} <small>of {trading.length} traded assets</small></dd></div>
      {best && <div><dt>Largest rise</dt><dd>{best.symbol} <small><Change value={best.change_percent} /></small></dd></div>}
      {worst && <div><dt>Largest fall</dt><dd>{worst.symbol} <small><Change value={worst.change_percent} /></small></dd></div>}
    </dl>
  );
}

export function MarketPage() {
  const { user, can } = useAuth();
  const { data, error, isPending, refetch } = useMarket();
  const preferred = useMemo(() => (user?.interests ?? []).flatMap((name) => INTERESTS[name] ?? []), [user]);

  return (
    <Page title="Markets" description={data?.clock && <ClockBanner clock={data.clock} />}>
      {isPending && <div className="panel"><Loading label="Loading the market…" /></div>}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && !data.clock && (
        <div className="panel" role="status">
          <Empty title="The first data import is in progress">It takes one to three minutes, then prices appear here.</Empty>
        </div>
      )}
      {data?.clock && (
        <>
          <Breadth market={data} />
          <SimulatedNotice quotes={data.quotes} />
          <QuoteTable
            quotes={data.quotes} base="/market" preferred={preferred}
            actions={(quote) => (
              <>
                <WatchButton symbol={quote.symbol} />
                {can("trading.use") && <Link className="button secondary small" to={`/trade/${quote.symbol}`} aria-label={`Trade ${quote.symbol}`}>Trade</Link>}
              </>
            )}
          />
        </>
      )}
    </Page>
  );
}
