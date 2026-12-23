import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../lib/api";
import { Empty, Failure, Loading, Panel, Segments } from "../../lib/ui";
import type { Quote } from "../market/api";
import { formatPrice } from "../market/format";

interface Level {
  price: number;
  quantity: number;
}

interface Book {
  /** Best price first, on both sides. */
  bids: Level[];
  asks: Level[];
  spread: number;
  /** Last trade first. */
  trades: { time: string; price: number; quantity: number; side: "buy" | "sell" }[];
}

function useBook(symbol: string, marketTime: string) {
  return useQuery({
    queryKey: ["book", symbol, marketTime],
    queryFn: () => api<Book>(`/market/assets/${encodeURIComponent(symbol)}/book`),
    placeholderData: (previous, query) => (query?.queryKey[1] === symbol ? keepPreviousData(previous) : undefined),
    gcTime: 10_000,
  });
}

const size = (value: number) => value.toLocaleString("en-US", { notation: value >= 100_000 ? "compact" : "standard", maximumFractionDigits: 1 });

/** Levels with the quantity added up from the best price: the bar behind shows the depth. */
function withDepth(levels: Level[]) {
  let total = 0;
  return levels.map((level) => ({ ...level, total: (total += level.quantity) }));
}

function Side({ levels, tone, most, quote }: { levels: (Level & { total: number })[]; tone: "up" | "down"; most: number; quote: Quote }) {
  return (
    <tbody className={`book-${tone}`}>
      {levels.map(({ price, quantity, total }) => (
        <tr key={price} style={{ backgroundSize: `${(total / most) * 100}% 100%` }}>
          <td className={tone}>{formatPrice(price, quote.asset_class)}</td>
          <td className="number">{size(quantity)}</td>
          <td className="number">{size(total)}</td>
        </tr>
      ))}
    </tbody>
  );
}

function BookTable({ book, quote }: { book: Book; quote: Quote }) {
  const bids = withDepth(book.bids);
  const asks = withDepth(book.asks);
  const most = Math.max(bids.at(-1)?.total ?? 1, asks.at(-1)?.total ?? 1);
  return (
    <table className="book">
      <thead><tr><th scope="col">Price</th><th scope="col" className="number">Quantity</th><th scope="col" className="number">Total</th></tr></thead>
      <Side levels={asks.toReversed()} tone="down" most={most} quote={quote} />
      <tbody><tr className="book-middle"><td>{formatPrice(quote.price, quote.asset_class)}</td><td colSpan={2} className="number">Spread {formatPrice(book.spread, quote.asset_class)}</td></tr></tbody>
      <Side levels={bids} tone="up" most={most} quote={quote} />
    </table>
  );
}

function Trades({ book, quote }: { book: Book; quote: Quote }) {
  if (book.trades.length === 0) return <Empty title="No trade yet today">The market day has just started.</Empty>;
  return (
    <table className="book">
      <thead><tr><th scope="col">Price</th><th scope="col" className="number">Quantity</th><th scope="col" className="number">Time</th></tr></thead>
      <tbody>
        {book.trades.map(({ time, price, quantity, side }) => (
          <tr key={time}>
            <td className={side === "buy" ? "up" : "down"}>{side === "buy" ? "▲" : "▼"} {formatPrice(price, quote.asset_class)}</td>
            <td className="number">{size(quantity)}</td>
            <td className="number">{time.slice(11, 16)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function OrderBook({ quote, marketTime }: { quote: Quote; marketTime: string }) {
  const [view, setView] = useState<"book" | "trades">("book");
  const { data, error, isPending, refetch } = useBook(quote.symbol, marketTime);
  return (
    <Panel title="Market depth" className="book-panel" actions={<span className="badge badge-warn">Simulated</span>}>
      <Segments
        label="Market depth view" value={view} onChange={setView}
        options={[{ id: "book", label: "Order book" }, { id: "trades", label: "Recent trades" }]}
      />
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && (view === "book" ? <BookTable book={data} quote={quote} /> : <Trades book={data} quote={quote} />)}
      <p className="muted message caption">Quantities are generated around the replayed price. Past order books are not public.</p>
    </Panel>
  );
}
