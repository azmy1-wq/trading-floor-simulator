import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { useMarket } from "./api";
import { Change, CLASSES, ClockBanner, formatPrice, SimulatedNotice, Source } from "./format";

export function MarketPage() {
  const { data, error, isPending } = useMarket();

  if (isPending) return <p role="status">Loading the market…</p>;
  if (!data) return <FormMessage error={error} />;

  return (
    <section>
      <h1>Market</h1>
      {!data.clock && (
        <p role="status">
          The first data import is in progress. It takes one to three minutes, then prices appear here.
        </p>
      )}
      {data.clock && <ClockBanner clock={data.clock} />}
      <SimulatedNotice quotes={data.quotes} />
      {CLASSES.map(({ id, title }) => {
        const quotes = data.quotes.filter((quote) => quote.asset_class === id);
        if (quotes.length === 0) return null;
        return (
          <div key={id}>
            <h2>{title}</h2>
            <div className="scroll">
              <table className="market">
                <thead>
                  <tr>
                    <th scope="col">Symbol</th>
                    <th scope="col">Name</th>
                    <th scope="col" className="number">Price (USD)</th>
                    <th scope="col" className="number">Day change</th>
                    <th scope="col" className="number">Day low</th>
                    <th scope="col" className="number">Day high</th>
                    <th scope="col">Per</th>
                    <th scope="col">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {quotes.map((quote) => (
                    <tr key={quote.symbol}>
                      <th scope="row"><Link to={`/market/${quote.symbol}`}>{quote.symbol}</Link></th>
                      <td>{quote.name}</td>
                      <td className="number">{formatPrice(quote.price, id)}</td>
                      <td className="number">
                        {quote.is_trading ? <Change value={quote.change_percent} /> : "Closed today"}
                      </td>
                      <td className="number">{formatPrice(quote.day_low, id)}</td>
                      <td className="number">{formatPrice(quote.day_high, id)}</td>
                      <td>{quote.unit}</td>
                      <td className="nowrap"><Source value={quote.source} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        );
      })}
    </section>
  );
}
