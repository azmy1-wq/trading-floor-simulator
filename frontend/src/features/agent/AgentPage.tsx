import { useState } from "react";
import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { ModelNotice } from "../ai/Notes";
import { useMarket } from "../market/api";
import { ClockBanner, formatDate } from "../market/format";
import { usePortfolioData, type Portfolio } from "../portfolio/api";
import { percent } from "../portfolio/format";
import { Performance } from "../portfolio/Performance";
import { OpenPositions } from "../portfolio/Positions";
import { Summary } from "../portfolio/Summary";
import { REGIMES, STRATEGIES, useAgent, useAgentChange, type Agent, type Judgement, type MarketState } from "./api";
import { Journal } from "./Journal";
import { SettingsForm } from "./SettingsForm";

function State({ market }: { market: MarketState }) {
  const strategy = STRATEGIES[market.strategy];
  return (
    <>
      <h2>Strategy for this market</h2>
      <p>
        The market is <strong>{REGIMES[market.regime].toLowerCase()}</strong>, so the agent
        uses “<strong>{strategy.title}</strong>”. {strategy.rule}
      </p>
      <p className="muted">
        At the close of {formatDate(market.as_of)}, the S&amp;P 500
        {market.distance === null
          ? " did not have enough history"
          : ` was ${percent(Math.abs(market.distance))} ${market.distance > 0 ? "above" : "below"} its 200-day average`}
        {market.volatility !== null && `, with a volatility of ${percent(market.volatility)} a year (nervous from 25%)`}.
      </p>
    </>
  );
}

function Controls({ agent }: { agent: Agent }) {
  const running = agent.status === "running";
  const change = useAgentChange("POST", running ? "/stop" : "/start");
  const restart = useAgentChange("POST", "/restart");
  const [asked, setAsked] = useState(false);
  return (
    <>
      <p>
        <span className={`badge ${running ? "badge-good" : "badge-warn"}`}>{running ? "Running" : "Stopped"}</span>{" "}
        {agent.last_day ? `Last decisions on ${formatDate(agent.last_day)}. ` : "No decision yet: it needs a few seconds. "}
        {!running && "It decides nothing. It keeps its positions, and their automatic sales stay active."}
      </p>
      <div className="actions">
        <button type="button" disabled={change.isPending} onClick={() => change.mutate(undefined)}>
          {running ? "Stop the agent" : "Start the agent"}
        </button>
        {asked ? (
          <>
            <span>Its positions and its journal are archived, and it starts again with the starting cash. Continue?</span>
            <button
              type="button" disabled={restart.isPending}
              onClick={() => restart.mutate(undefined, { onSuccess: () => setAsked(false) })}
            >
              Yes, start again
            </button>
            <button type="button" className="secondary" onClick={() => setAsked(false)}>Cancel</button>
          </>
        ) : (
          <button type="button" className="secondary" onClick={() => setAsked(true)}>Start again from zero</button>
        )}
      </div>
      <FormMessage error={change.error ?? restart.error} />
    </>
  );
}

function Money({ id, marketTime }: { id: number; marketTime: string }) {
  const { data, error, isPending } = usePortfolioData<Portfolio>(id, "", marketTime);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  return (
    <>
      <Summary portfolio={data} />
      <Performance id={id} marketTime={marketTime} />
      <h2>What it holds</h2>
      {data.open_positions.length === 0 ? <p>Only cash for now.</p> : (
        <>
          <OpenPositions portfolio={data} />
          <p className="muted">
            You can sell one of these positions yourself from the <Link to="/portfolio">Portfolio</Link> page. Only the
            agent can buy here.
          </p>
        </>
      )}
    </>
  );
}

function Judged({ title, right, value }: { title: string; right: string; value: Judgement | null }) {
  return (
    <tr>
      <th scope="row">{title}</th>
      <td className="number">{value ? value.count.toLocaleString("en-US") : 0}</td>
      <td className="number">{value ? percent(value.average_return, 2) : "n/a"}</td>
      <td>{value ? `${percent(value.right_share)} ${right}` : "None is five days old yet"}</td>
    </tr>
  );
}

function Results({ record }: Pick<Agent, "record">) {
  const count = (record.buy?.count ?? 0) + (record.sell?.count ?? 0);
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Decisions</th>
              <th scope="col" className="number">Number</th>
              <th scope="col" className="number">Average change of the price in 5 days</th>
              <th scope="col">Right direction</th>
            </tr>
          </thead>
          <tbody>
            <Judged title="Purchases" right="were followed by a rise" value={record.buy} />
            <Judged title="Sales" right="were followed by a fall" value={record.sell} />
          </tbody>
        </table>
      </div>
      <p className="muted">
        {record.everything !== null &&
          `On the same days, all the assets it reviewed changed by ${percent(record.everything, 2)} on average. Good purchases do better than this figure, good sales do worse. `}
        {count < 100 && "There are too few decisions to conclude. "}
        Costs are not counted here: the value of the portfolio includes them.
        {record.average_rating !== null &&
          ` Your average rating: ${record.average_rating.toFixed(1)} out of 5, for ${record.ratings} ${record.ratings === 1 ? "decision" : "decisions"}.`}
      </p>
    </>
  );
}

export function AgentPage() {
  const market = useMarket();
  const clock = market.data?.clock;
  const { data, error } = useAgent(clock?.market_time);
  const agent = data?.agent;
  return (
    <section>
      <h1>Trading agent</h1>
      {clock && <ClockBanner clock={clock} />}
      <FormMessage error={market.error ?? error} />
      {market.data && !clock && <p role="status">The first data import is in progress. The agent can start after it.</p>}
      {clock && !data && !error && <Loading />}
      {data && clock && (
        <>
          <p>
            The agent buys and sells by itself with virtual money, in a portfolio of its own. At the start of each market
            day it reads the state of the market, chooses a strategy, then reviews each asset with the predictions of the
            trend model. All its orders go through the same risk check as yours, and it writes down why it decided.
          </p>
          {data.model ? <ModelNotice model={data.model} /> : (
            <p className="notice">The trend model is being trained. The agent waits for it. This takes about a minute.</p>
          )}
          {agent && <Controls agent={agent} />}
          {data.market && <State market={data.market} />}
          {agent && (
            <>
              <h2>Its portfolio</h2>
              <Money key={agent.portfolio_id} id={agent.portfolio_id} marketTime={clock.market_time} />
              <h2>Its decisions</h2>
              <Journal key={agent.id} marketTime={clock.market_time} />
              <h2>Were they good?</h2>
              <Results record={agent.record} />
            </>
          )}
          <h2>{agent ? "Settings" : "Create your agent"}</h2>
          <SettingsForm key={agent?.id ?? 0} current={agent?.settings ?? null} />
        </>
      )}
    </section>
  );
}
