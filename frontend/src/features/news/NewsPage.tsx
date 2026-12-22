import { useState } from "react";
import { useMarket } from "../market/api";
import { ArticleList } from "./ArticleList";

export function NewsPage() {
  const [symbol, setSymbol] = useState("");
  const quotes = useMarket().data?.quotes.filter((quote) => quote.asset_class !== "bond") ?? [];
  return (
    <section>
      <h1>News</h1>
      <label className="field narrow">
        <span>Asset</span>
        <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
          <option value="">All</option>
          {quotes.map((quote) => (
            <option key={quote.symbol} value={quote.symbol}>{quote.name}</option>
          ))}
        </select>
      </label>
      <ArticleList symbol={symbol || undefined} />
    </section>
  );
}
