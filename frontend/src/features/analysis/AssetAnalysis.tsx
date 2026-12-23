import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { Empty, Failure, Loading, Page } from "../../lib/ui";
import { useMarket, type Quote } from "../market/api";
import { AssetSelect } from "../market/AssetSelect";
import { Instrument } from "../market/AssetPage";
import { ClockBanner } from "../market/format";
import { PeriodPicker } from "../market/PeriodPicker";
import { useAnalysis } from "./api";
import { Fundamental } from "./Fundamental";
import { Technical } from "./Technical";

/** Indicators from past prices, and ratios from the accounts of companies. */
export function AssetAnalysis({ quote, marketTime }: { quote: Quote; marketTime: string }) {
  const [days, setDays] = useState(365);
  const { data, error, isPending, isPlaceholderData, refetch } = useAnalysis(quote.symbol, days, marketTime);
  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  return (
    <>
      <div className="spaced"><PeriodPicker value={days} onChange={setDays} intraday={false} /></div>
      <Technical points={data.points} quote={quote} period={isPlaceholderData ? null : `${quote.symbol} ${days}`} />
      {data.ratios && <Fundamental ratios={data.ratios} />}
    </>
  );
}

export function AnalysisPage() {
  const wanted = useParams().symbol?.toUpperCase();
  const navigate = useNavigate();
  const { data, error, isPending, refetch } = useMarket();
  const symbol = wanted ?? data?.quotes[0]?.symbol;
  const quote = data?.quotes.find((item) => item.symbol === symbol);
  useEffect(() => {
    if (!wanted && symbol) void navigate(`/analysis/${symbol}`, { replace: true });
  }, [wanted, symbol, navigate]);
  return (
    <Page
      title="Asset analysis"
      description="Technical indicators for every asset, and fundamental ratios for companies."
      actions={data && symbol && <AssetSelect quotes={data.quotes} value={symbol} onChange={(next) => void navigate(`/analysis/${next}`)} />}
    >
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && !quote && <Empty title="This asset is not available">Choose another one in the list.</Empty>}
      {data?.clock && quote && (
        <>
          <Instrument quote={quote} />
          <ClockBanner clock={data.clock} />
          <AssetAnalysis key={quote.symbol} quote={quote} marketTime={data.clock.market_time} />
        </>
      )}
    </Page>
  );
}
