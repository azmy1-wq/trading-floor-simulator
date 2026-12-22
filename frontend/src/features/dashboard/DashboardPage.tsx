import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { usePredictions } from "../ai/api";
import { ModelNotice } from "../ai/Notes";
import { PredictionTable } from "../ai/PredictionsPage";
import { LearningPanel } from "../learning/LearnPage";
import type { Market } from "../market/api";
import { Change, formatPrice } from "../market/format";
import { ArticleList } from "../news/ArticleList";
import { Orders } from "../orders/Orders";
import { usePortfolioData, type Portfolio } from "../portfolio/api";
import { Performance } from "../portfolio/Performance";
import { PortfolioGate } from "../portfolio/PortfolioGate";
import { OpenPositions } from "../portfolio/Positions";
import { Summary } from "../portfolio/Summary";
import { RiskSummary } from "../risk/Risk";

interface Context {
  portfolio: Portfolio;
  market: Market;
  marketTime: string;
}

/** The largest moves of the day, up or down. */
function Movers({ market }: { market: Market }) {
  const moves = market.quotes
    .filter((quote) => quote.is_trading && quote.change_percent !== null)
    .toSorted((a, b) => Math.abs(b.change_percent ?? 0) - Math.abs(a.change_percent ?? 0))
    .slice(0, 5);
  if (moves.length === 0) return <p>No asset is traded today.</p>;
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

/** The predictions furthest from one half. */
function TopPredictions({ marketTime }: { marketTime: string }) {
  const { data, error, isPending } = usePredictions(marketTime.slice(0, 10));
  if (isPending) return <p role="status">Loading…</p>;
  if (!data) return <FormMessage error={error} />;
  if (!data.model) return <p>The models are being trained.</p>;
  return (
    <>
      <ModelNotice model={data.model} />
      <PredictionTable predictions={data.predictions.slice(0, 5)} />
      <p><Link to="/predictions">All predictions</Link></p>
    </>
  );
}

const PANELS: Record<string, { title: string; wide?: boolean; show: (context: Context) => ReactNode }> = {
  value: { title: "Portfolio value", wide: true, show: ({ portfolio }) => <Summary portfolio={portfolio} /> },
  performance: {
    title: "Performance", wide: true,
    show: ({ portfolio, marketTime }) => <Performance id={portfolio.id} marketTime={marketTime} />,
  },
  positions: { title: "Open positions", wide: true, show: ({ portfolio }) => <OpenPositions portfolio={portfolio} /> },
  risk: { title: "Risk", show: ({ portfolio, marketTime }) => <RiskSummary id={portfolio.id} marketTime={marketTime} /> },
  market: { title: "Largest moves today", show: ({ market }) => <Movers market={market} /> },
  orders: {
    title: "Recent orders", wide: true,
    show: ({ portfolio, marketTime }) => <Orders id={portfolio.id} marketTime={marketTime} limit={5} />,
  },
  predictions: { title: "AI predictions", wide: true, show: ({ marketTime }) => <TopPredictions marketTime={marketTime} /> },
  learning: { title: "Learning", show: () => <LearningPanel /> },
  news: { title: "News", wide: true, show: () => <ArticleList pageSize={5} /> },
};
const ALL = Object.keys(PANELS);
const LAYOUT = ["dashboard"];

function Panels({ portfolioId, market, marketTime }: { portfolioId: number; market: Market; marketTime: string }) {
  const queryClient = useQueryClient();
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

  if (portfolio.isPending || layout.isPending) return <p role="status">Loading…</p>;
  if (!portfolio.data) return <FormMessage error={portfolio.error} />;
  const context: Context = { portfolio: portfolio.data, market, marketTime };
  const shown = (layout.data?.panels ?? ALL).filter((name) => name in PANELS);
  const hidden = ALL.filter((name) => !shown.includes(name));
  const move = (index: number, step: number) => {
    const next = [...shown];
    next.splice(index + step, 0, ...next.splice(index, 1));
    save.mutate(next);
  };
  return (
    <>
      <div className="actions">
        <button type="button" className="secondary" aria-pressed={editing} onClick={() => setEditing(!editing)}>
          {editing ? "Finish" : "Customise this page"}
        </button>
        {editing && hidden.map((name) => (
          <button key={name} type="button" className="secondary" onClick={() => save.mutate([...shown, name])}>
            Add: {PANELS[name]?.title}
          </button>
        ))}
      </div>
      <FormMessage error={save.error ?? layout.error ?? portfolio.error} />
      {shown.length === 0 && <p>This page is empty. Choose “Customise this page” to add panels.</p>}
      <div className="cards panels">
        {shown.map((name, index) => {
          const panel = PANELS[name];
          if (!panel) return null;
          return (
            <section key={name} aria-label={panel.title} className={panel.wide ? "card wide" : "card"}>
              <h2>{panel.title}</h2>
              {editing && (
                <div className="actions">
                  <button type="button" className="secondary" disabled={index === 0} onClick={() => move(index, -1)}>
                    Move up
                  </button>
                  <button
                    type="button" className="secondary" disabled={index === shown.length - 1}
                    onClick={() => move(index, 1)}
                  >
                    Move down
                  </button>
                  <button
                    type="button" className="secondary"
                    onClick={() => save.mutate(shown.filter((other) => other !== name))}
                  >
                    Remove
                  </button>
                </div>
              )}
              {panel.show(context)}
            </section>
          );
        })}
      </div>
    </>
  );
}

export function DashboardPage() {
  return (
    <PortfolioGate title="Dashboard">
      {(current, market, marketTime) => (
        <Panels key={current.id} portfolioId={current.id} market={market} marketTime={marketTime} />
      )}
    </PortfolioGate>
  );
}
