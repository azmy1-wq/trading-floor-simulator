import type { ReactNode } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading, Panel } from "../../lib/ui";
import { CLASSES } from "../market/format";
import { usePortfolioData } from "../portfolio/api";
import { money, percent, ratio } from "../portfolio/format";
import { PortfolioGate } from "../portfolio/PortfolioGate";

interface Exposure {
  name: string;
  value: number;
  share: number;
  limit: number | null;
}

interface RiskReport {
  history_days: number;
  value_at_risk: number | null;
  value_at_risk_share: number | null;
  value_at_risk_limit: number;
  expected_shortfall: number | null;
  volatility: number | null;
  beta: number | null;
  bond_duration: number | null;
  sharpe_ratio: number | null;
  max_drawdown: number | null;
  performance_days: number;
  herfindahl: number | null;
  equivalent_holdings: number | null;
  by_asset: Exposure[];
  by_class: Exposure[];
  by_currency: Exposure[];
  correlation: { symbols: string[]; values: (number | null)[][] } | null;
}

const useRisk = (id: number, marketTime: string) => usePortfolioData<RiskReport>(id, "/risk", marketTime);
const className = (name: string) => CLASSES.find(({ id }) => id === name)?.title ?? name;

/** The bar is full at the limit. The text carries the same information. */
function Exposures({ title, items, label = (name) => name }: {
  title: string;
  items: Exposure[];
  label?: (name: string) => string;
}) {
  return (
    <div className="card">
      <h2>{title}</h2>
      {items.length === 0 && <p>Nothing held.</p>}
      {items.map(({ name, value, share, limit }) => {
        const used = share / (limit ?? 1);
        return (
          <div key={name} className="exposure">
            <span>{label(name)}</span>
            <span className="number">
              {money(value)}, {percent(share)}{limit !== null && ` of ${percent(limit, 0)}`}
            </span>
            <span className="bar" aria-hidden="true">
              <span className={used > 1 ? "over" : undefined} style={{ width: `${Math.min(used, 1) * 100}%` }} />
            </span>
            {used > 1 && <strong className="message-bad">Above the limit</strong>}
          </div>
        );
      })}
    </div>
  );
}

export function RiskSummary({ id, marketTime }: { id: number; marketTime: string }) {
  const { data, error, isPending } = useRisk(id, marketTime);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  if (data.by_asset.length === 0) return <p>Only cash: no market risk.</p>;
  return (
    <dl className="facts">
      <div>
        <dt>Possible loss in one day (VaR 95%)</dt>
        <dd>{data.value_at_risk === null ? "Not enough history" : money(data.value_at_risk)}</dd>
      </div>
      <div><dt>Volatility</dt><dd>{data.volatility === null ? "n/a" : percent(data.volatility)}</dd></div>
      <div><dt>Diversification</dt><dd>like {data.equivalent_holdings?.toFixed(1)} equal holdings</dd></div>
    </dl>
  );
}

function Content({ id, marketTime }: { id: number; marketTime: string }) {
  const { data, error, isPending } = useRisk(id, marketTime);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  const held = data.by_asset.length > 0;
  const missing = held ? "Not enough history" : "Nothing held";
  const early = `Available after 20 market days (${data.performance_days} so far)`;
  const rows: [name: string, value: ReactNode, meaning: string][] = [
    [
      "Value at Risk, 95%, 1 day",
      data.value_at_risk === null || data.value_at_risk_share === null
        ? missing
        : `${money(data.value_at_risk)} (${percent(data.value_at_risk_share, 2)}, limit ${percent(data.value_at_risk_limit, 0)})`,
      "On 95 days out of 100, the loss of one day should stay below this amount.",
    ],
    [
      "Expected shortfall, 95%",
      data.expected_shortfall === null ? missing : money(data.expected_shortfall),
      "Average loss on the 5 worst days out of 100.",
    ],
    [
      "Yearly volatility",
      data.volatility === null ? missing : percent(data.volatility),
      "Size of the usual ups and downs. The S&P 500 is often between 10% and 20%.",
    ],
    [
      "Beta",
      data.beta === null ? missing : ratio(data.beta),
      "Reaction to the American market: with a beta of 0.5, a 2% fall of the S&P 500 costs about 1%.",
    ],
    [
      "Bond duration",
      data.bond_duration === null ? "No bonds" : `${data.bond_duration.toFixed(2)} years`,
      "Approximate loss, in percent of the bonds, if interest rates rise by one point.",
    ],
    [
      "Concentration (Herfindahl)",
      data.herfindahl === null || data.equivalent_holdings === null
        ? missing
        : `${data.herfindahl.toFixed(2)}, like ${data.equivalent_holdings.toFixed(1)} equal holdings`,
      "1 means everything in a single asset. The closer to 0, the more diversified.",
    ],
    [
      "Sharpe ratio",
      data.sharpe_ratio === null ? early : ratio(data.sharpe_ratio),
      "Return above the risk-free rate, for each unit of risk taken. Higher is better.",
    ],
    [
      "Largest fall",
      data.max_drawdown === null ? "Not enough history" : percent(data.max_drawdown, 2),
      "Largest fall of the portfolio from its highest value.",
    ],
  ];
  return (
    <>
      <FormMessage error={error} />
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Indicator</th>
              <th scope="col">Value</th>
              <th scope="col">Meaning</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, value, meaning]) => (
              <tr key={name} data-guide={name.startsWith("Value at Risk") ? "risk-value" : undefined}>
                <th scope="row">{name}</th>
                <td>{value}</td>
                <td className="muted">{meaning}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.history_days > 0 && (
        <p className="muted">
          The first four indicators apply the {data.history_days} past market days to what you hold today. The
          future can be worse than the past.
        </p>
      )}
      <Panel title="Exposure" guide="risk-exposure">
        <p className="muted">“15% of 25%” means that 15% of the portfolio is used, out of 25% allowed. A purchase that would exceed a limit is refused. A price increase can exceed one: nothing is sold for you.</p>
        <div className="cards">
          <Exposures title="By asset" items={data.by_asset} />
          <Exposures title="By asset class" items={data.by_class} label={className} />
          <Exposures title="By currency" items={data.by_currency} />
        </div>
      </Panel>
      {data.correlation && (
        <Panel title="Correlation">
          <p className="muted">
            1: the two assets move together. 0: no link. Below 0: they move in opposite directions, which lowers the risk.
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Asset</th>
                  {data.correlation.symbols.map((symbol) => <th key={symbol} scope="col" className="number">{symbol}</th>)}
                </tr>
              </thead>
              <tbody>
                {data.correlation.values.map((row, index) => (
                  <tr key={data.correlation?.symbols[index]}>
                    <th scope="row">{data.correlation?.symbols[index]}</th>
                    {row.map((value, column) => (
                      <td key={data.correlation?.symbols[column]} className="number">
                        {value === null ? "n/a" : ratio(value)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </>
  );
}

export function RiskPage() {
  return (
    <PortfolioGate title="Portfolio risk">
      {(current, _market, marketTime) => <Content key={current.id} id={current.id} marketTime={marketTime} />}
    </PortfolioGate>
  );
}
