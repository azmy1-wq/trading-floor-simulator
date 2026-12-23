import { useState } from "react";
import { Page } from "../../lib/ui";
import { useMarket } from "../market/api";
import { ArticleList } from "./ArticleList";

export function NewsPage() {
  const [symbol, setSymbol] = useState("");
  const quotes = useMarket().data?.quotes.filter((quote) => quote.asset_class !== "bond") ?? [];
  return (
    <Page title="News" description="Articles about the assets, with the tone found by the word list." actions={
      <label className="picker">
        <span>Asset</span>
        <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
          <option value="">All</option>
          {quotes.map((quote) => (
            <option key={quote.symbol} value={quote.symbol}>{quote.name}</option>
          ))}
        </select>
      </label>
    }>
      <div className="panel"><ArticleList symbol={symbol || undefined} /></div>
    </Page>
  );
}
