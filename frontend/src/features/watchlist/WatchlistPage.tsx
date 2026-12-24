import { useMemo } from "react";
import { Link } from "react-router";
import { Empty, Failure, Loading, Page } from "../../lib/ui";
import { useMarket, type Quote } from "../market/api";
import { Change, ClockBanner, formatPrice } from "../market/format";
import { useAuth } from "../auth/AuthContext";
import { useWatch, useWatchlist } from "./api";
import { WatchButton } from "./WatchButton";

const difference = ({ price, previous_close: before, asset_class: type }: Quote) => {
  if (before === null) return "n/a";
  const change = price - before;
  return `${change < 0 ? "−" : "+"}${formatPrice(Math.abs(change), type)}`;
};

/** The assets that the user follows, with their current prices. */
export function Watchlist({ quotes, compact = false }: { quotes: Quote[]; compact?: boolean }) {
  const { can } = useAuth();
  const { data, error, isPending, refetch } = useWatchlist();
  const watch = useWatch();
  const followed = useMemo(
    () => (data ?? []).flatMap((symbol) => quotes.find((quote) => quote.symbol === symbol) ?? []), [data, quotes],
  );
  const others = quotes.filter(({ symbol }) => !data?.includes(symbol));

  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  return (
    <>
      <div className="toolbar">
        {others.length > 0 && (
          <label className="picker">
            <span className="hidden">Add an asset</span>
            <select
              value="" disabled={watch.isPending} aria-label="Add an asset"
              onChange={(event) => watch.mutate({ symbol: event.target.value, follow: true })}
            >
              <option value="" disabled>Add an asset…</option>
              {others.map(({ symbol, name }) => <option key={symbol} value={symbol}>{symbol}, {name}</option>)}
            </select>
          </label>
        )}
      </div>
      <Failure error={watch.error} />
      {followed.length === 0 ? (
        <Empty title="Your watchlist is empty">Add an asset above, or press the star next to it on the markets page.</Empty>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Asset</th>
                <th scope="col" className="number">Last price</th>
                <th scope="col" className="number">Change</th>
                <th scope="col" className="number">Change (%)</th>
                <th scope="col"><span className="hidden">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {followed.map((quote) => (
                <tr key={quote.symbol}>
                  <th scope="row"><span className="asset-name"><Link to={`/market/${quote.symbol}`}>{quote.symbol}</Link><small>{quote.name}</small></span></th>
                  <td className="number">{formatPrice(quote.price, quote.asset_class)}</td>
                  <td className="number">{quote.is_trading ? difference(quote) : "Closed"}</td>
                  <td className="number">{quote.is_trading ? <Change value={quote.change_percent} /> : "today"}</td>
                  <td className="number">
                    <span className="row-actions">
                      {!compact && can("trading.use") && <Link className="button secondary small" to={`/trade/${quote.symbol}`} aria-label={`Trade ${quote.symbol}`}>Trade</Link>}
                      <WatchButton symbol={quote.symbol} />
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function WatchlistPage() {
  const { data, error, isPending, refetch } = useMarket();
  return (
    <Page title="Watchlist" description="The assets you follow. The list is saved in your account.">
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data?.clock && <><div className="panel" data-guide="watchlist"><Watchlist quotes={data.quotes} /></div><div className="spaced"><ClockBanner clock={data.clock} /></div></>}
      {data && !data.clock && <Empty title="The first data import is in progress">Prices appear here in one to three minutes.</Empty>}
    </Page>
  );
}
