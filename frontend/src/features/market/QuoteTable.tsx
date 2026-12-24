import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Empty, Segments } from "../../lib/ui";
import type { AssetClass, Quote } from "./api";
import { Change, CLASSES, formatPrice, Source } from "./format";

type Category = AssetClass | "all";
type Sort = "class" | "symbol" | "up" | "down";

const SORTS: Record<Sort, string> = { class: "Category", symbol: "Symbol", up: "Largest rise", down: "Largest fall" };

/** Where the current price stands between the lowest and the highest of the day. */
function DayRange({ quote }: { quote: Quote }) {
  const { day_low: low, day_high: high, price, asset_class: type } = quote;
  if (high <= low) return <>{formatPrice(price, type)}</>;
  const place = Math.min(Math.max((price - low) / (high - low), 0), 1) * 100;
  return (
    <span className="day-range">
      <span>{formatPrice(low, type)}</span>
      <span className="track" aria-hidden="true"><span style={{ left: `${place}%` }} /></span>
      <span>{formatPrice(high, type)}</span>
    </span>
  );
}

/** Search, categories and sorting over the current quotes. */
export function QuoteTable({ quotes, base, preferred = [], actions }: {
  quotes: Quote[];
  /** Address of the pages of the assets. */
  base: string;
  /** Categories shown first. */
  preferred?: AssetClass[];
  actions?: (quote: Quote) => ReactNode;
}) {
  const [text, setText] = useState("");
  const [category, setCategory] = useState<Category>("all");
  const [sort, setSort] = useState<Sort>("class");

  const rows = useMemo(() => {
    const wanted = text.trim().toLowerCase();
    const order = [...preferred, ...CLASSES.map(({ id }) => id).filter((id) => !preferred.includes(id))];
    const change = (quote: Quote) => (quote.is_trading ? (quote.change_percent ?? 0) : 0);
    return quotes
      .filter((quote) => category === "all" || quote.asset_class === category)
      .filter(({ symbol, name, sector }) => [symbol, name, sector ?? ""].some((value) => value.toLowerCase().includes(wanted)))
      .toSorted((a, b) => {
        if (sort === "up") return change(b) - change(a);
        if (sort === "down") return change(a) - change(b);
        const byClass = sort === "class" ? order.indexOf(a.asset_class) - order.indexOf(b.asset_class) : 0;
        return byClass || a.symbol.localeCompare(b.symbol);
      });
  }, [quotes, text, category, sort, preferred]);

  return (
    <>
      <div className="toolbar">
        <input
          type="search" aria-label="Search the markets" placeholder="Symbol, name or sector" value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Segments
          label="Category" value={category} onChange={setCategory}
          options={[{ id: "all", label: "All" }, ...CLASSES.map(({ id, title }) => ({ id, label: title }))]}
        />
        <label className="picker">
          Sort by{" "}
          <select value={sort} onChange={(event) => setSort(event.target.value as Sort)}>
            {Object.entries(SORTS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
      </div>
      {rows.length === 0 ? (
        <div className="panel">
          <Empty
            title="No asset matches"
            action={<button type="button" className="secondary" onClick={() => { setText(""); setCategory("all"); }}>Show all assets</button>}
          >
            Try another word or another category.
          </Empty>
        </div>
      ) : (
        <div className="scroll">
          <table className="market">
            <thead>
              <tr>
                <th scope="col">Asset</th>
                <th scope="col">Category</th>
                <th scope="col" className="number">Price (USD)</th>
                <th scope="col" className="number">Day change</th>
                <th scope="col">Range of the day</th>
                <th scope="col">Source</th>
                {actions && <th scope="col"><span className="hidden">Actions</span></th>}
              </tr>
            </thead>
            <tbody>
              {rows.map((quote) => (
                <tr key={quote.symbol}>
                  <th scope="row"><span className="asset-name"><Link to={`${base}/${quote.symbol}`} data-guide={`asset:${quote.symbol}`}>{quote.symbol}</Link><small>{quote.name}</small></span></th>
                  <td className="muted">{quote.sector ?? CLASSES.find(({ id }) => id === quote.asset_class)?.title}</td>
                  <td className="number">{formatPrice(quote.price, quote.asset_class)}<small className="muted">per {quote.unit}</small></td>
                  <td className="number">{quote.is_trading ? <Change value={quote.change_percent} /> : <span className="muted">Closed today</span>}</td>
                  <td className="number"><DayRange quote={quote} /></td>
                  <td className="nowrap muted"><Source value={quote.source} /></td>
                  {actions && <td className="number"><span className="row-actions">{actions(quote)}</span></td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
