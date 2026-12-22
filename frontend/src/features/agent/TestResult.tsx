import { useCallback, useMemo, useState } from "react";
import { Chart, Key, type Line } from "../market/Chart";
import { formatDate } from "../market/format";
import { money, percent, ratio } from "../portfolio/format";
import { REGIMES, type AgentTest, type Regime } from "./api";

const CURVES = {
  agent: { title: "The agent", tone: "blue" },
  equal_parts: { title: "Same assets, equal parts, never sold", tone: "orange" },
  market: { title: "S&P 500 fund, never sold", tone: "grey" },
} as const;

export function TestResult({ test }: { test: AgentTest }) {
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);
  const lines = useMemo<Line[]>(
    () =>
      // The agent is drawn last, on top.
      test.curves.toReversed().map(({ name, values }) => ({
        tone: CURVES[name].tone,
        points: test.dates.map((date, index) => ({ date, value: values[index] ?? 0 })),
      })),
    [test],
  );
  const found = hovered === null ? -1 : test.dates.indexOf(hovered);
  const day = found >= 0 ? found : test.dates.length - 1;
  const [first, last] = [test.dates[0] ?? "", test.dates.at(-1) ?? ""];
  const states = (Object.keys(REGIMES) as Regime[]).filter((name) => test.regimes[name]);
  const agent = test.curves.find(({ name }) => name === "agent");
  const best = Math.max(...test.curves.map(({ metrics }) => metrics.final_value));
  return (
    <>
      <h3>Test from {formatDate(first)} to {formatDate(last)}</h3>
      {agent && agent.metrics.final_value < best && (
        <p className="notice">With these settings, the agent did worse than doing nothing after a first purchase.</p>
      )}
      <p className="legend">
        {formatDate(test.dates[day] ?? last)}:{" "}
        {test.curves.map(({ name, values }) => (
          <span key={name} className="legend-item">
            <Key tone={CURVES[name].tone} /> {CURVES[name].title} {money(values[day] ?? 0)}
          </span>
        ))}
      </p>
      <Chart
        label="Value of the agent's portfolio in the test, compared with two portfolios that never sell"
        lines={lines} digits={0} height={320} period={`${first} ${last}`} onHover={onHover}
      />
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Portfolio</th>
              <th scope="col" className="number">Final value</th>
              <th scope="col" className="number">Return</th>
              <th scope="col" className="number">Volatility</th>
              <th scope="col" className="number">Sharpe</th>
              <th scope="col" className="number">Largest fall</th>
              <th scope="col" className="number">Trades</th>
              <th scope="col" className="number">Fees</th>
              <th scope="col" className="number">Average part invested</th>
            </tr>
          </thead>
          <tbody>
            {test.curves.map(({ name, metrics }) => (
              <tr key={name}>
                <th scope="row">{CURVES[name].title}</th>
                <td className="number">{money(metrics.final_value)}</td>
                <td className="number">{percent(metrics.total_return)}</td>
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
      <p>
        State of the market during the test:{" "}
        {states.map((name) => `${REGIMES[name].toLowerCase()} ${test.regimes[name]} days`).join(", ")}.
      </p>
      <p className="muted">
        {test.assets} assets, {test.dates.length} days. Each day used predictions from a model that had only seen earlier
        days, and each trade paid {percent(test.costs.commission, 2)} commission
        and {percent(test.costs.half_spread + test.costs.slippage, 2)} spread and slippage. The news is left out: old articles are
        missing. Trying many settings until one wins proves nothing about the future.
      </p>
    </>
  );
}
