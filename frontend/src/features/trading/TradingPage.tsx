import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { Empty, Failure, Loading, Panel, Segments } from "../../lib/ui";
import { useMarket, type Market, type Quote } from "../market/api";
import { AssetSelect } from "../market/AssetSelect";
import { Instrument } from "../market/AssetPage";
import { SimulatedNotice } from "../market/format";
import { PriceChart } from "../market/PriceChart";
import { Orders } from "../orders/Orders";
import { OrderTicket } from "../orders/OrderTicket";
import { usePortfolioData, type Portfolio, type PortfolioSummary } from "../portfolio/api";
import { PortfolioGate } from "../portfolio/PortfolioGate";
import { OpenPositions } from "../portfolio/Positions";
import { useAssistant } from "../assistant/context";
import { useAuth } from "../auth/AuthContext";
import { OrderBook } from "./OrderBook";
import { WatchButton } from "../watchlist/WatchButton";

const LAST = "traded-symbol";

type View = "positions" | "orders";

function Desk({ current, quote, marketTime }: { current: PortfolioSummary; quote: Quote; marketTime: string }) {
  const [parameters] = useSearchParams();
  const [view, setView] = useState<View>("positions");
  const portfolio = usePortfolioData<Portfolio>(current.id, "", marketTime);
  const { can } = useAuth();
  const { ask } = useAssistant();
  const side = parameters.get("side") === "sell" ? "sell" : "buy";
  return (
    <>
      <Instrument quote={quote}>
        <WatchButton symbol={quote.symbol} text />
        {can("learning.use") && (
          <button type="button" className="secondary" onClick={() => ask(`Should I use a market or a limit order for ${quote.symbol}?`)}><Sparkles size={16} /> Ask the assistant</button>
        )}
      </Instrument>
      <SimulatedNotice quotes={[quote]} />
      <div className="desk">
        <div className="stack">
          <div className="panel"><PriceChart quote={quote} marketTime={marketTime} height={420} /></div>
          <Panel
            title={view === "positions" ? "Open positions" : "Orders"}
            actions={
              <Segments
                label="Under the chart" value={view} onChange={setView}
                options={[{ id: "positions", label: "Positions" }, { id: "orders", label: "Orders" }]}
              />
            }
          >
            {view === "orders" && <Orders id={current.id} marketTime={marketTime} />}
            {view === "positions" && (portfolio.data ? <OpenPositions portfolio={portfolio.data} /> : <Loading />)}
          </Panel>
        </div>
        <Panel title="Order">
          {portfolio.isPending && <Loading />}
          <Failure error={portfolio.data ? null : portfolio.error} onRetry={() => void portfolio.refetch()} />
          {portfolio.data && (
            <OrderTicket key={`${current.id} ${quote.symbol} ${side}`} quote={quote} portfolio={portfolio.data} firstSide={side} />
          )}
        </Panel>
        <OrderBook quote={quote} marketTime={marketTime} />
      </div>
    </>
  );
}

function Chosen({ current, market, marketTime, symbol }: {
  current: PortfolioSummary; market: Market; marketTime: string; symbol: string;
}) {
  const quote = market.quotes.find((item) => item.symbol === symbol);
  useEffect(() => {
    if (quote) localStorage.setItem(LAST, quote.symbol);
  }, [quote]);
  if (!quote) return <Empty title={`${symbol} is not available`}>Choose another asset in the list.</Empty>;
  return <Desk current={current} quote={quote} marketTime={marketTime} />;
}

export function TradingPage() {
  const wanted = useParams().symbol?.toUpperCase();
  const navigate = useNavigate();
  const { data } = useMarket();
  const symbol = wanted ?? localStorage.getItem(LAST) ?? data?.quotes[0]?.symbol ?? "";
  return (
    <PortfolioGate
      title="Trading" hideReplay
      tools={data && data.quotes.length > 0 && <AssetSelect quotes={data.quotes} value={symbol} onChange={(next) => void navigate(`/trade/${next}`)} />}
    >
      {(current, market, marketTime) => <Chosen current={current} market={market} marketTime={marketTime} symbol={symbol} />}
    </PortfolioGate>
  );
}
