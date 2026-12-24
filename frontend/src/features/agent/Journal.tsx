import { useState } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { Explanation } from "../ai/Explanation";
import { formatDate } from "../market/format";
import { plainPrice } from "../orders/api";
import { formatQuantity, money, percent } from "../portfolio/format";
import {
  CHECKS, REGIMES, STRATEGIES, useAgentChange, useDecision, useDecisions,
  type Action, type Check, type Decision, type DecisionDetail,
} from "./api";

const PAGE = 20;
const FILTERS: { label: string; actions: Action[] }[] = [
  { label: "Purchases and sales", actions: ["buy", "sell"] },
  { label: "No action", actions: ["hold"] },
  { label: "All", actions: [] },
];

function Outcome({ action, order_status }: Pick<Decision, "action" | "order_status">) {
  if (action === "hold") return <span className="badge">No action</span>;
  const label = action === "buy" ? "Buy" : "Sell";
  if (order_status === "filled") return <span className="badge badge-good">{label}</span>;
  if (order_status === "rejected") return <span className="badge badge-bad">{label}, refused</span>;
  return <span className="badge">{label}, too small</span>;
}

/** After five market days. The arrow and the sign carry the direction. */
function Result({ value }: { value: number | null }) {
  if (value === null) return <span className="muted">Not over</span>;
  const text = percent(Math.abs(value));
  if (text === "0.0%") return <>{text}</>;
  return value > 0 ? <span className="up">▲ +{text}</span> : <span className="down">▼ −{text}</span>;
}

function Needs({ name, level }: Check) {
  const text = CHECKS[name];
  if (!text) return <>{name}</>;
  return <>{text.needs}{level !== null && text.show && ` ${text.show(level)}`}</>;
}

function Checks({ checks }: { checks: Check[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Condition</th>
            <th scope="col" className="number">Observed</th>
            <th scope="col">Needed</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {checks.map((check) => (
            <tr key={check.name}>
              <th scope="row">{CHECKS[check.name]?.label ?? check.name}</th>
              <td className="number">{check.value !== null && (CHECKS[check.name]?.show?.(check.value) ?? check.value)}</td>
              <td><Needs {...check} /></td>
              <td>
                <span className={`badge ${check.passed ? "badge-good" : ""}`}>{check.passed ? "Met" : "Not met"}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function OrderText({ order, action }: { order: NonNullable<DecisionDetail["order"]>; action: Action }) {
  return (
    <>
      <p>
        {order.price !== null
          ? `${action === "buy" ? "Bought" : "Sold"} ${formatQuantity(order.quantity)} at ${plainPrice(order.price)}, with ${money(order.fees ?? 0)} of fees.`
          : `The risk check refused this order for ${formatQuantity(order.quantity)}. Nothing was traded.`}
      </p>
      {order.risk_reasons.length > 0 && (
        <>
          <p>What the risk check said:</p>
          <ul>{order.risk_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
        </>
      )}
    </>
  );
}

function Rating({ decision }: { decision: DecisionDetail }) {
  const rate = useAgentChange<{ rating: number | null }>("PUT", `/decisions/${decision.id}/rating`);
  const shown = rate.isPending ? rate.variables.rating : decision.rating;
  return (
    <>
      <div className="actions" role="group" aria-label="Your rating of this decision">
        <span>Your rating, from 1 (bad) to 5 (good):</span>
        {[1, 2, 3, 4, 5].map((value) => (
          <button
            key={value} type="button" className="secondary" aria-pressed={shown === value} disabled={rate.isPending}
            onClick={() => rate.mutate({ rating: decision.rating === value ? null : value })}
          >
            {value}
          </button>
        ))}
      </div>
      <FormMessage error={rate.error} />
    </>
  );
}

/** The explanation opens under a long table: bring it into view. */
const reveal = (section: HTMLElement | null) => section?.scrollIntoView?.({ block: "start", behavior: "smooth" });

function Detail({ id }: { id: number }) {
  const { data, error, isPending } = useDecision(id);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  const met = data.checks.every(({ passed }) => passed);
  return (
    <section ref={reveal} className="card spaced" data-guide="agent-why" aria-label={`Decision on ${data.name}`}>
      <h3>{data.name}, {formatDate(data.day)}</h3>
      <p>
        The market was {REGIMES[data.regime].toLowerCase()}, so the agent used the
        strategy “{STRATEGIES[data.strategy].title}”. {STRATEGIES[data.strategy].rule}
      </p>
      <p>
        <strong>
          {data.action === "buy" && "Every condition was met: the agent decided to buy."}
          {data.action === "sell" && "The prediction became too weak: the agent decided to sell."}
          {data.action === "hold" && (met ? "The agent did nothing." : "At least one condition was not met: the agent did nothing.")}
        </strong>
      </p>
      <Checks checks={data.checks} />
      {data.order && <OrderText order={data.order} action={data.action} />}
      <h3>Why the model answered {percent(data.probability)}</h3>
      <p className="muted">
        This is the probability that the price rises in five trading days. In the past, prices
        rose {percent(data.usual)} of the time: only the distance from this figure is a signal.
      </p>
      {data.base_probability !== null && data.steps.length > 0 ? (
        <Explanation prediction={{ probability: data.probability, base_probability: data.base_probability, steps: data.steps }} />
      ) : (
        <p>The details are no longer stored: the model was replaced since then.</p>
      )}
      <Rating decision={data} />
    </section>
  );
}

export function Journal({ marketTime }: { marketTime: string }) {
  const [filter, setFilter] = useState(0);
  const [offset, setOffset] = useState(0);
  const [opened, setOpened] = useState<number | null>(null);
  const { data, error, isPending } = useDecisions(FILTERS[filter]?.actions ?? [], offset, PAGE, marketTime);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  return (
    <>
      <div className="actions" role="group" aria-label="Decisions shown">
        {FILTERS.map(({ label }, index) => (
          <button
            key={label} type="button" className="secondary" data-guide={`agent-filter-${index}`} aria-pressed={index === filter}
            onClick={() => {
              setFilter(index);
              setOffset(0);
              setOpened(null);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <FormMessage error={error} />
      {data.items.length === 0 ? (
        <p>No decision of this kind yet. The agent decides once, at the start of each market day.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col">Asset</th>
                <th scope="col">Decision</th>
                <th scope="col">Strategy</th>
                <th scope="col" className="number">Prediction (usual)</th>
                <th scope="col" className="number">Price 5 days later</th>
                <th scope="col">Why</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.id}>
                  <td className="nowrap">{formatDate(item.day)}</td>
                  <th scope="row">{item.name}</th>
                  <td className="nowrap"><Outcome {...item} /></td>
                  <td>{STRATEGIES[item.strategy].title}</td>
                  <td className="number">{percent(item.probability)} ({percent(item.usual)})</td>
                  <td className="number"><Result value={item.result} /></td>
                  <td>
                    <button
                      type="button" className="secondary" data-guide="agent-explain" aria-expanded={opened === item.id}
                      aria-label={`Explain the decision on ${item.name}, ${formatDate(item.day)}`}
                      onClick={() => setOpened(opened === item.id ? null : item.id)}
                    >
                      {opened === item.id ? "Close" : "Explain"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data.total > PAGE && (
        <div className="pager spaced">
          <button type="button" className="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
            Newer
          </button>
          <span>{offset + 1} to {Math.min(offset + PAGE, data.total)} of {data.total.toLocaleString("en-US")}</span>
          <button type="button" className="secondary" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>
            Older
          </button>
        </div>
      )}
      {opened !== null && <Detail key={opened} id={opened} />}
    </>
  );
}
