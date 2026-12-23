import { useState } from "react";
import { Link } from "react-router";
import { About, Empty, Failure, Loading, Page, Panel } from "../../lib/ui";
import { useMarket } from "../market/api";
import { ratio } from "../portfolio/format";
import { ArticleList } from "../news/ArticleList";
import { useModels, useTones, type AssetTone } from "./api";

/** Green for a positive average, red for a negative one, from the middle. */
function Score({ value }: { value: number }) {
  const size = Math.min(Math.abs(value), 1) * 50;
  return (
    <span className="probability">
      <span className="balance" aria-hidden="true">
        <span className={value < 0 ? "falling" : "rising"} style={{ width: `${size}%`, left: `${value < 0 ? 50 - size : 50}%` }} />
      </span>
      {ratio(value)}
    </span>
  );
}

function Tones({ tones }: { tones: AssetTone[] }) {
  if (tones.length === 0) {
    return <Empty title="No article was read yet">Articles arrive with the data import, which needs an internet connection.</Empty>;
  }
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Asset</th>
            <th scope="col" className="number">Positive</th>
            <th scope="col" className="number">Neutral</th>
            <th scope="col" className="number">Negative</th>
            <th scope="col" className="number">Average, from −1 to 1</th>
          </tr>
        </thead>
        <tbody>
          {tones.map((item) => (
            <tr key={item.symbol}>
              <th scope="row"><Link to={`/market/${item.symbol}`}>{item.name}</Link></th>
              <td className="number">{item.positive}</td>
              <td className="number">{item.neutral}</td>
              <td className="number">{item.negative}</td>
              <td className="number"><Score value={item.score} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SentimentPage() {
  const tones = useTones();
  const models = useModels();
  const [symbol, setSymbol] = useState("");
  const quotes = useMarket().data?.quotes.filter((quote) => quote.asset_class !== "bond") ?? [];
  const words = models.data?.models.find(({ code }) => code === "news_tone")?.versions.find(({ status }) => status === "active")
    ?.metrics as Record<"positive_words" | "negative_words", number> | undefined;
  return (
    <Page title="Sentiment analysis" description="Is the news about an asset good or bad?">
      <About
        items={[
          { title: "Input", text: "The last 20 articles of each asset: title and summary, at their real dates." },
          { title: "Output", text: "Positive, neutral or negative for each article, with the words that decided, and an average by asset." },
          {
            title: "Method",
            text: words
              ? `A list of ${words.positive_words} positive and ${words.negative_words} negative words of financial English. A negation reverses the next word.`
              : "A list of positive and negative words of financial English.",
          },
          {
            title: "Limits",
            text: "It misses irony and context, and its quality was not measured on articles labelled by people. The price predictions do not use it.",
          },
        ]}
      />
      <Panel title="Tone by asset">
        {tones.isPending && <Loading />}
        <Failure error={tones.data ? null : tones.error} onRetry={() => void tones.refetch()} />
        {tones.data && <Tones tones={tones.data} />}
      </Panel>
      <Panel
        title="Articles read"
        actions={
          <label className="picker">
            <span>Asset</span>
            <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
              <option value="">All</option>
              {quotes.map((quote) => <option key={quote.symbol} value={quote.symbol}>{quote.name}</option>)}
            </select>
          </label>
        }
      >
        <ArticleList symbol={symbol || undefined} pageSize={10} />
      </Panel>
    </Page>
  );
}
