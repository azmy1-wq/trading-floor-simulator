import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { Empty, Failure, Loading, Panel, Segments } from "../../lib/ui";
import { RecentActivity } from "../activity/Activity";
import { usePredictions } from "../ai/api";
import { ModelNotice } from "../ai/Notes";
import { PredictionTable } from "../ai/PredictionsPage";
import { useAuth } from "../auth/AuthContext";
import { CardPanel } from "../card/CardPage";
import { GuideCard } from "../guide/GuidePanels";
import { LearningPanel } from "../learning/LearnPage";
import type { AssetClass, Market } from "../market/api";
import { AssetSelect } from "../market/AssetSelect";
import { Change, CLASSES, formatPrice } from "../market/format";
import { PriceChart } from "../market/PriceChart";
import { ArticleList } from "../news/ArticleList";
import { Orders } from "../orders/Orders";
import { Allocation } from "../portfolio/Allocation";
import { usePortfolioData, type Portfolio } from "../portfolio/api";
import { DailyResults, Performance } from "../portfolio/Performance";
import { PortfolioGate } from "../portfolio/PortfolioGate";
import { OpenPositions } from "../portfolio/Positions";
import { Summary } from "../portfolio/Summary";
import { RiskSummary } from "../risk/Risk";
import { Watchlist } from "../watchlist/WatchlistPage";

interface Context {
  portfolio: Portfolio;
  market: Market;
  marketTime: string;
}

type Group = "index" | AssetClass;

/** The index fund first, then each category. */
function MarketOverview({ market }: { market: Market }) {
  const [group, setGroup] = useState<Group>("stock");
  const index = market.quotes.find(({ symbol }) => symbol === "SPY");
  const rows = market.quotes.filter((quote) => quote.asset_class === group && quote !== index);
  return (
    <>
      {index && (
        <p className="between message index-line">
          <Link to={`/market/${index.symbol}`}>S&amp;P 500, through its fund SPY</Link>
          <span className="number">{formatPrice(index.price, index.asset_class)} <Change value={index.change_percent} /></span>
        </p>
      )}
      <Segments label="Category" value={group} onChange={setGroup} options={CLASSES.map(({ id, title }) => ({ id, label: title }))} />
      <table className="spaced">
        <tbody>
          {rows.map((quote) => (
            <tr key={quote.symbol}>
              <th scope="row"><span className="asset-name"><Link to={`/market/${quote.symbol}`}>{quote.symbol}</Link><small>{quote.name}</small></span></th>
              <td className="number">{formatPrice(quote.price, quote.asset_class)}</td>
              <td className="number">{quote.is_trading ? <Change value={quote.change_percent} /> : "Closed"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** The largest moves of the day, up or down. */
function Movers({ market }: { market: Market }) {
  const moves = market.quotes
    .filter((quote) => quote.is_trading && quote.change_percent !== null)
    .toSorted((a, b) => Math.abs(b.change_percent ?? 0) - Math.abs(a.change_percent ?? 0))
    .slice(0, 5);
  if (moves.length === 0) return <Empty title="No asset is traded today" />;
  return (
    <table>
      <tbody>
        {moves.map((quote) => (
          <tr key={quote.symbol}>
            <th scope="row"><Link to={`/market/${quote.symbol}`}>{quote.symbol}</Link></th>
            <td className="number">{formatPrice(quote.price, quote.asset_class)}</td>
            <td className="number"><Change value={quote.change_percent} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PriceHistory({ market, marketTime }: { market: Market; marketTime: string }) {
  const [symbol, setSymbol] = useState("SPY");
  const quote = market.quotes.find((item) => item.symbol === symbol) ?? market.quotes[0];
  if (!quote) return <Empty title="No asset is available" />;
  return (
    <PriceChart
      quote={quote} marketTime={marketTime} height={430}
      tools={<AssetSelect quotes={market.quotes} value={quote.symbol} onChange={setSymbol} />}
    />
  );
}

/** The predictions furthest from one half. */
function TopPredictions({ marketTime }: { marketTime: string }) {
  const { data, error, isPending, refetch } = usePredictions(marketTime.slice(0, 10));
  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  if (!data.model) return <Empty title="The models are being trained" />;
  return (
    <>
      <ModelNotice model={data.model} />
      <PredictionTable predictions={data.predictions.slice(0, 5)} />
    </>
  );
}

const more = (to: string, label: string) => <Link to={to}>{label}</Link>;

interface PanelKind {
  title: string;
  size: string;
  action?: ReactNode;
  permission?: string;
  /** Figures that carry their own frame. */
  bare?: boolean;
  show: (context: Context) => ReactNode;
}

const PANELS: Record<string, PanelKind> = {
  summary: { title: "Portfolio summary", size: "span-12", bare: true, show: ({ portfolio }) => <Summary portfolio={portfolio} /> },
  performance: {
    title: "Portfolio performance", size: "span-8", action: more("/portfolio", "Open the portfolio"),
    show: ({ portfolio, marketTime }) => <Performance id={portfolio.id} marketTime={marketTime} />,
  },
  allocation: { title: "Asset allocation", size: "span-4", show: ({ portfolio }) => <Allocation portfolio={portfolio} /> },
  markets: { title: "Market overview", size: "span-4", action: more("/market", "All markets"), show: ({ market }) => <MarketOverview market={market} /> },
  prices: {
    title: "Market prices", size: "span-8",
    show: ({ market, marketTime }) => <PriceHistory market={market} marketTime={marketTime} />,
  },
  watchlist: { title: "Watchlist", size: "span-6", action: more("/watchlist", "Open"), show: ({ market }) => <Watchlist quotes={market.quotes} compact /> },
  activity: {
    title: "Recent activity", size: "span-6", action: more("/portfolio/history", "Full history"),
    show: ({ portfolio }) => <RecentActivity portfolioId={portfolio.id} limit={6} />,
  },
  daily: { title: "Daily performance", size: "span-6", show: ({ portfolio, marketTime }) => <DailyResults id={portfolio.id} marketTime={marketTime} /> },
  risk: {
    title: "Risk summary", size: "span-6", action: more("/risk", "Full risk report"),
    show: ({ portfolio, marketTime }) => <RiskSummary id={portfolio.id} marketTime={marketTime} />,
  },
  positions: { title: "Open positions", size: "span-12", show: ({ portfolio }) => <OpenPositions portfolio={portfolio} /> },
  movers: { title: "Largest moves today", size: "span-4", show: ({ market }) => <Movers market={market} /> },
  orders: { title: "Recent orders", size: "span-12", show: ({ portfolio, marketTime }) => <Orders id={portfolio.id} marketTime={marketTime} limit={5} /> },
  predictions: {
    title: "AI predictions", size: "span-8", action: more("/predictions", "All predictions"),
    show: ({ marketTime }) => <TopPredictions marketTime={marketTime} />,
  },
  card: { title: "Demo card", size: "span-6", permission: "learning.use", action: more("/card", "Open the card"), show: () => <CardPanel /> },
  learning: { title: "Learning", size: "span-6", permission: "learning.use", action: more("/learn", "Open the Learn hub"), show: () => <LearningPanel /> },
  news: { title: "News", size: "span-12", show: () => <ArticleList pageSize={5} /> },
};
/** What a new user sees. The other panels can be added. */
const USUAL = ["summary", "performance", "allocation", "prices", "markets", "watchlist", "activity", "card", "learning", "daily", "risk"];
const LAYOUT = ["dashboard"];

function Panels({ portfolioId, market, marketTime }: { portfolioId: number; market: Market; marketTime: string }) {
  const queryClient = useQueryClient();
  const { can } = useAuth();
  const [editing, setEditing] = useState(false);
  const portfolio = usePortfolioData<Portfolio>(portfolioId, "", marketTime);
  const layout = useQuery({
    queryKey: LAYOUT,
    queryFn: () => api<{ panels: string[] } | null>("/users/me/dashboard"),
  });
  const save = useMutation({
    mutationFn: (panels: string[]) => api<unknown>("/users/me/dashboard", { method: "PUT", body: { panels } }),
    onMutate: (panels) => queryClient.setQueryData(LAYOUT, { panels }),
    // Only a failure needs the stored layout again: a later click may already have changed it.
    onError: () => queryClient.invalidateQueries({ queryKey: LAYOUT }),
    scope: { id: "dashboard" },
  });

  if (portfolio.isPending || layout.isPending) return <div className="panel"><Loading /></div>;
  if (!portfolio.data) return <Failure error={portfolio.error} onRetry={() => void portfolio.refetch()} />;
  const context: Context = { portfolio: portfolio.data, market, marketTime };
  const all = Object.keys(PANELS).filter((name) => !PANELS[name]?.permission || can(PANELS[name].permission));
  const shown = (layout.data?.panels ?? USUAL).filter((name) => all.includes(name));
  const hidden = all.filter((name) => !shown.includes(name));
  const move = (index: number, step: number) => {
    const next = [...shown];
    next.splice(index + step, 0, ...next.splice(index, 1));
    save.mutate(next);
  };
  return (
    <>
      <FormMessage error={save.error ?? layout.error ?? portfolio.error} />
      {editing && (
        <div className="panel spaced-below">
          <p className="message">Move or remove the panels below, or add another one. The layout is saved in your account.</p>
          <div className="actions">
            {hidden.map((name) => (
              <button key={name} type="button" className="secondary" onClick={() => save.mutate([...shown, name])}>Add: {PANELS[name]?.title}</button>
            ))}
            <button type="button" className="secondary" onClick={() => save.mutate(USUAL)}>Use the original layout</button>
          </div>
        </div>
      )}
      {shown.length === 0 && <div className="panel"><Empty title="This page is empty">Choose “Customise this page” to add panels.</Empty></div>}
      <div className="grid">
        {shown.map((name, index) => {
          const panel = PANELS[name];
          if (!panel) return null;
          const tools = editing && (
            <span className="row-actions">
              <button type="button" className="ghost icon" aria-label={`Move up: ${panel.title}`} disabled={index === 0} onClick={() => move(index, -1)}><ArrowUp size={16} /></button>
              <button type="button" className="ghost icon" aria-label={`Move down: ${panel.title}`} disabled={index === shown.length - 1} onClick={() => move(index, 1)}><ArrowDown size={16} /></button>
              <button type="button" className="ghost icon" aria-label={`Remove: ${panel.title}`} onClick={() => save.mutate(shown.filter((other) => other !== name))}><X size={16} /></button>
            </span>
          );
          return panel.bare && !editing
            ? <section key={name} className={panel.size} aria-label={panel.title}>{panel.show(context)}</section>
            : <Panel key={name} title={panel.title} className={panel.size} actions={tools || panel.action}>{panel.show(context)}</Panel>;
        })}
      </div>
      <div className="actions">
        <button type="button" className="secondary" aria-pressed={editing} onClick={() => setEditing(!editing)}>
          {editing ? "Finish" : "Customise this page"}
        </button>
      </div>
    </>
  );
}

export function DashboardPage() {
  return (
    <PortfolioGate title="Overview">
      {(current, market, marketTime) => (
        <>
          <GuideCard />
          <Panels key={current.id} portfolioId={current.id} market={market} marketTime={marketTime} />
        </>
      )}
    </PortfolioGate>
  );
}
