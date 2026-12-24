import { useState } from "react";
import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { About, Empty, Loading, Panel } from "../../lib/ui";
import { formatDate } from "../market/format";
import { usePortfolioChange, usePortfolioData } from "../portfolio/api";
import { formatQuantity, money, percent } from "../portfolio/format";
import { PortfolioGate } from "../portfolio/PortfolioGate";
import { report } from "../guide/signals";
import { PROFILES, type Measures, type Profile, type Recommendation } from "./api";

const MEASURES: { label: string; show: (value: Measures) => string }[] = [
  { label: "Cash", show: ({ cash }) => percent(cash) },
  { label: "Volatility a year", show: ({ volatility }) => percent(volatility) },
  { label: "Loss exceeded one day in 20 (VaR 95%)", show: ({ value_at_risk }) => percent(value_at_risk, 2) },
  {
    label: "Spread as much as this number of equal holdings",
    show: ({ equivalent_holdings }) => (equivalent_holdings === null ? "n/a" : equivalent_holdings.toFixed(1)),
  },
];

function Effect({ measures }: Pick<Recommendation, "measures">) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Measured on the last year of prices</th>
            <th scope="col" className="number">Today</th>
            <th scope="col" className="number">After these orders</th>
          </tr>
        </thead>
        <tbody>
          {MEASURES.map(({ label, show }) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td className="number">{show(measures.before)}</td>
              <td className="number">{show(measures.after)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function reason({ probability, usual, target }: Recommendation["lines"][number]): string {
  if (probability === null || usual === null) return "No prediction: chosen for its risk";
  const gap = `${percent(probability)}, usual ${percent(usual)}`;
  if (target === 0) return `Prediction ${gap}: the money is better placed elsewhere`;
  if (Math.abs(probability - usual) < 0.005) return `Prediction ${gap}: neutral`;
  return `Prediction ${gap}: ${probability > usual ? "raises" : "lowers"} its share`;
}

function Lines({ lines }: Pick<Recommendation, "lines">) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Asset</th>
            <th scope="col" className="number">Share today</th>
            <th scope="col" className="number">Share proposed</th>
            <th scope="col" className="number">Order</th>
            <th scope="col" className="number">Volatility a year</th>
            <th scope="col">Reason</th>
          </tr>
        </thead>
        <tbody>
          {lines.map((line) => (
            <tr key={line.symbol}>
              <th scope="row"><Link to={`/market/${line.symbol}`}>{line.name}</Link></th>
              <td className="number">{percent(line.current)}</td>
              <td className="number">{percent(line.target)}</td>
              <td className="number">
                {line.trade === 0 ? "None" : `${line.trade > 0 ? "Buy" : "Sell"} ${money(Math.abs(line.trade))}`}
              </td>
              <td className="number">{percent(line.volatility)}</td>
              <td>{reason(line)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const OUTCOMES = {
  filled: { label: "Done", tone: "badge-good" },
  rejected: { label: "Refused by the risk check", tone: "badge-bad" },
  closed: { label: "Not sent", tone: "" },
};

function Outcomes({ results }: Pick<Recommendation, "results">) {
  if (results.length === 0) return <p>No order was needed.</p>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Order</th>
            <th scope="col">Result</th>
            <th scope="col">Message</th>
          </tr>
        </thead>
        <tbody>
          {results.map(({ symbol, side, quantity, status, reasons }) => (
            <tr key={symbol}>
              <th scope="row">{side === "buy" ? "Buy" : "Sell"} {formatQuantity(quantity)} {symbol}</th>
              <td className="nowrap"><span className={`badge ${OUTCOMES[status].tone}`}>{OUTCOMES[status].label}</span></td>
              <td>{reasons.join(" ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Shown({ item }: { item: Recommendation }) {
  const answer = usePortfolioChange();
  const send = (choice: "accept" | "dismiss") =>
    answer.mutate({ path: `/${item.portfolio_id}/recommendations/${item.id}/${choice}`, method: "POST" });
  const orders = item.lines.filter(({ trade }) => trade !== 0).length;
  return (
    <Panel title={`${PROFILES[item.profile].title} proposal of ${formatDate(item.market_day)}`} guide="proposal">
      {!item.uses_model && (
        <p className="notice">The trend model was not ready, so this proposal only spreads the risk.</p>
      )}
      <Effect measures={item.measures} />
      <h3>Proposed shares</h3>
      <Lines lines={item.lines} />
      {item.status === "proposed" && item.is_outdated && (
        <p className="notice">The market moved to another day. Ask for a new proposal to use today's prices.</p>
      )}
      {item.status === "proposed" && !item.is_outdated && (
        orders === 0 ? <p>This portfolio is already close to the proposal: there is nothing to do.</p> : (
          <>
            <p>
              Accepting sends {orders} {orders === 1 ? "order" : "orders"} at market price, sales first, for
              about {money(item.measures.fees)} of costs. The risk check can still refuse an order.
            </p>
            <div className="actions">
              <button type="button" disabled={answer.isPending} onClick={() => send("accept")}>
                {answer.isPending ? "Sending…" : "Accept and send the orders"}
              </button>
              <button type="button" className="secondary" disabled={answer.isPending} onClick={() => send("dismiss")}>
                Refuse
              </button>
            </div>
          </>
        )
      )}
      <FormMessage error={answer.error} />
      {item.status === "dismissed" && <p>You refused this proposal. Nothing was traded.</p>}
      {item.status === "accepted" && (
        <>
          <h3>Orders sent</h3>
          <Outcomes results={item.results} />
        </>
      )}
      <details>
        <summary>How is a proposal calculated?</summary>
        <p>
          The risk comes from the daily returns of the last year, and from the way assets move together. The method is
          the one of Markowitz, with limits: no asset above 95% of what the platform allows, the same for each class of
          assets, no borrowing and no short sale. A prediction above the usual share of rises adds an expected gain. Only
          a tenth of this gain is counted, because the model is barely better than chance.
        </p>
      </details>
    </Panel>
  );
}

const STATUS = { proposed: "Waiting for your answer", accepted: "Accepted", dismissed: "Refused" };

function Content({ id, marketDate }: { id: number; marketDate: string }) {
  const [profile, setProfile] = useState<Profile>("balanced");
  const [opened, setOpened] = useState<number | null>(null);
  const { data, error, isPending } = usePortfolioData<Recommendation[]>(id, "/recommendations", marketDate);
  const ask = usePortfolioChange<Recommendation>();
  const shown = data?.find((item) => item.id === opened) ?? data?.[0];
  return (
    <>
      <About
        items={[
          { title: "Input", text: "Your positions and cash, one year of prices, and the predictions of the trend model." },
          { title: "Output", text: "A share for each asset, with the orders to get there. Nothing is bought or sold before you accept." },
          { title: "Evaluation", text: "Cash, volatility and Value at Risk of your portfolio, today and after the orders." },
          { title: "Limits", text: "Past risk can change, and the predictions are barely better than chance, so they count little." },
        ]}
      />
      <form
        className="wide-form panel"
        onSubmit={(event) => {
          event.preventDefault();
          ask.mutate(
            { path: `/${id}/recommendations`, method: "POST", body: { profile } },
            { onSuccess: (item) => {
              setOpened(item.id);
              report("proposal");
            } },
          );
        }}
      >
        <div className="cards choices" role="radiogroup" data-guide="risk-profile" aria-label="How much risk do you accept?">
          {(Object.keys(PROFILES) as Profile[]).map((name) => (
            <div key={name} className="card">
              <label>
                <input type="radio" name="profile" checked={profile === name} onChange={() => setProfile(name)} />
                <strong>{PROFILES[name].title}</strong>
              </label>
              <p className="muted">{PROFILES[name].rule}</p>
            </div>
          ))}
        </div>
        <FormMessage error={ask.error} />
        <button type="submit" data-guide="proposal-ask" disabled={ask.isPending}>{ask.isPending ? "Calculating…" : "Ask for a proposal"}</button>
      </form>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data?.length === 0 && <div className="panel"><Empty title="No proposal yet">Choose how much risk you accept, then ask for a proposal.</Empty></div>}
      {shown && <Shown key={shown.id} item={shown} />}
      {data && data.length > 1 && (
        <Panel title="Last proposals">
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Market day</th>
                  <th scope="col">Profile</th>
                  <th scope="col">Answer</th>
                  <th scope="col">Details</th>
                </tr>
              </thead>
              <tbody>
                {data.map((item) => (
                  <tr key={item.id}>
                    <th scope="row">{formatDate(item.market_day)}</th>
                    <td>{PROFILES[item.profile].title}</td>
                    <td>{item.status === "proposed" && item.is_outdated ? "No answer" : STATUS[item.status]}</td>
                    <td>
                      <button
                        type="button" className="secondary" aria-pressed={item.id === shown?.id}
                        aria-label={`Show proposal ${item.id}`} onClick={() => setOpened(item.id)}
                      >
                        Show
                      </button>
                    </td>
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

export function RecommendationsPage() {
  return (
    <PortfolioGate title="Recommendations" personal>
      {(current, _market, marketTime) => (
        <Content key={current.id} id={current.id} marketDate={marketTime.slice(0, 10)} />
      )}
    </PortfolioGate>
  );
}
