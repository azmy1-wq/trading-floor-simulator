import { useCallback, useMemo, useState } from "react";
import { Chart, Key, type Line } from "../market/Chart";
import { formatDate, formatPrice } from "../market/format";
import { formatQuantity, Gain, money, percent, ratio } from "../portfolio/format";
import { STRATEGIES, type Backtest, type Result } from "./api";

function settings({ strategy }: Result): string {
  const list = STRATEGIES[strategy.type].settings.map(({ name, label }) => `${label}: ${strategy[name]}`).join(", ");
  return list && ` ${list}.`;
}

function Trades({ test, result }: { test: Backtest; result: Result }) {
  if (result.trades.length === 0) return <p>No trade: the strategy never gave a buying signal.</p>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Day</th>
            <th scope="col">Operation</th>
            <th scope="col" className="number">Quantity</th>
            <th scope="col" className="number">Price</th>
            <th scope="col" className="number">Fees</th>
            <th scope="col" className="number">Profit or loss</th>
          </tr>
        </thead>
        <tbody>
          {result.trades.map((trade) => (
            <tr key={trade.date}>
              <th scope="row">{formatDate(trade.date)}</th>
              <td>{trade.side === "buy" ? "Buy" : "Sell"}</td>
              <td className="number">{formatQuantity(trade.quantity)}</td>
              <td className="number">{formatPrice(trade.price, test.asset_class)}</td>
              <td className="number">{money(trade.fees)}</td>
              <td className="number">{trade.profit !== null && <Gain value={trade.profit} />}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Comparison({ test }: { test: Backtest }) {
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);
  const lines = useMemo<Line[]>(
    () =>
      test.results.map(({ strategy, values }) => ({
        tone: STRATEGIES[strategy.type].tone,
        points: test.dates.map((date, index) => ({ date, value: values[index] ?? 0 })),
      })),
    [test],
  );
  const found = hovered === null ? -1 : test.dates.indexOf(hovered);
  const day = found >= 0 ? found : test.dates.length - 1;
  const best = Math.max(...test.results.map(({ metrics }) => metrics.final_value));
  const costs = test.costs.half_spread + test.costs.slippage;
  return (
    <>
      <h2>{test.name}, {formatDate(test.start_date)} to {formatDate(test.end_date)}</h2>
      <p className="muted">
        {money(test.initial_cash)} at the start for each strategy, on the same {test.dates.length} days and with the same
        costs: {percent(test.costs.commission, 2)} commission and {percent(costs, 2)} spread and slippage at each trade.
      </p>
      <p className="legend">
        {formatDate(test.dates[day] ?? test.end_date)}:{" "}
        {test.results.map(({ strategy, values }) => (
          <span key={strategy.type} className="legend-item">
            <Key tone={STRATEGIES[strategy.type].tone} /> {STRATEGIES[strategy.type].title} {money(values[day] ?? 0)}
          </span>
        ))}
      </p>
      <Chart
        label={`Value of each strategy on ${test.name}`} lines={lines} digits={0} height={340}
        period={String(test.id)} onHover={onHover}
      />
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Strategy</th>
              <th scope="col" className="number">Final value</th>
              <th scope="col" className="number">Return</th>
              <th scope="col" className="number">Per year</th>
              <th scope="col" className="number">Volatility</th>
              <th scope="col" className="number">Sharpe</th>
              <th scope="col" className="number">Largest fall</th>
              <th scope="col" className="number">Trades</th>
              <th scope="col" className="number">Fees</th>
              <th scope="col" className="number">Time invested</th>
            </tr>
          </thead>
          <tbody>
            {test.results.map(({ strategy, metrics }) => (
              <tr key={strategy.type}>
                <th scope="row">
                  {STRATEGIES[strategy.type].title}{" "}
                  {test.results.length > 1 && metrics.final_value === best && <span className="badge badge-good">Best value</span>}
                </th>
                <td className="number">{money(metrics.final_value)}</td>
                <td className="number">{percent(metrics.total_return)}</td>
                <td className="number">{percent(metrics.annual_return)}</td>
                <td className="number">{percent(metrics.volatility)}</td>
                <td className="number">{metrics.sharpe_ratio === null ? "n/a" : ratio(metrics.sharpe_ratio)}</td>
                <td className="number">{percent(metrics.max_drawdown)}</td>
                <td className="number">{metrics.trades}</td>
                <td className="number">{money(metrics.fees)}</td>
                <td className="number">{percent(metrics.time_invested, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Sharpe: return above the risk-free rate ({percent(test.risk_free_rate)}), for each unit of risk. Dividends are not
        counted. A strategy that won in the past can lose in the future, above all if you tried many settings to find it.
      </p>
      {test.results.map((result) => (
        <details key={result.strategy.type}>
          <summary>
            Trades of {STRATEGIES[result.strategy.type].title} ({result.metrics.trades})
          </summary>
          <p className="muted">
            {STRATEGIES[result.strategy.type].rule}{settings(result)}
            {result.metrics.sales > 0 && ` ${result.metrics.winning_sales} of ${result.metrics.sales} sales made a profit.`}
          </p>
          <Trades test={test} result={result} />
        </details>
      ))}
    </>
  );
}
