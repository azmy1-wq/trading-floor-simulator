import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import { Empty, Failure, Loading } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { usePublicBars, usePublicMarket } from "./api";
import { Instrument } from "./AssetPage";
import { Chart, closingLine } from "./Chart";
import { ClockBanner, decimals, SimulatedNotice } from "./format";
import { PeriodPicker } from "./PeriodPicker";
import { QuoteTable } from "./QuoteTable";

/** The markets without an account: prices and history. Trading needs one. */
export function ExplorePage() {
  const { user } = useAuth();
  const wanted = useParams().symbol?.toUpperCase();
  const [days, setDays] = useState(365);
  const { data, error, isPending, refetch } = usePublicMarket();
  const quote = data?.quotes.find(({ symbol }) => symbol === (wanted ?? "SPY")) ?? (wanted ? undefined : data?.quotes[0]);
  const bars = usePublicBars(quote?.symbol, days, data?.clock?.market_time.slice(0, 10));
  const isBond = quote?.asset_class === "bond";
  const lines = useMemo(() => (isBond ? [closingLine(bars.data ?? [])] : []), [isBond, bars.data]);
  useEffect(() => {
    window.scrollTo?.(0, 0);
  }, [wanted]);

  return (
    <div className="wrap explore">
      {isPending && <Loading label="Loading the market…" />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && !data.clock && <Empty title="The first data import is in progress">It takes one to three minutes, then prices appear here.</Empty>}
      {data?.clock && wanted && !quote && <Empty title={`${wanted} is not available`} action={<Link to="/explore">See all markets</Link>} />}
      {data?.clock && quote && (
        <>
          <Instrument quote={quote}>
            {user
              ? <Link className="button" to={`/trade/${quote.symbol}`}>Trade {quote.symbol}</Link>
              : <Link className="button" to="/register">Create an account to trade</Link>}
          </Instrument>
          <div className="panel">
            <div className="toolbar"><PeriodPicker value={days} onChange={setDays} intraday={false} /></div>
            <Failure error={bars.error} onRetry={() => void bars.refetch()} />
            <Chart
              label={`Daily prices of ${quote.name}`} candles={isBond ? undefined : bars.data} lines={lines} area volume
              digits={decimals(quote.asset_class)} height={360}
              period={bars.data && !bars.isPlaceholderData ? `${quote.symbol} ${days}` : null}
            />
          </div>
        </>
      )}
      {data?.clock && (
        <>
          <h2>All markets</h2>
          <ClockBanner clock={data.clock} />
          <SimulatedNotice quotes={data.quotes} />
          <div className="spaced"><QuoteTable quotes={data.quotes} base="/explore" /></div>
        </>
      )}
    </div>
  );
}
