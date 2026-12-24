import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { formatDate, Source } from "../market/format";
import { money, percent } from "../portfolio/format";
import {
  ASSET_LIST, ASSETS, runKey, useLearningChange, useRun, useScenarios, type Run, type Scenario, type Split,
} from "./api";
import { report } from "../guide/signals";
import { LearnFrame } from "./LearnPage";
import { WeekChart, type WeekLine } from "./WeekChart";

const signed = (value: number) => `${value > 0 ? "+" : ""}${percent(value)}`;
const SHORT = { shares: "Shares", bonds: "Bonds", gold: "Gold" } as const;
const TONES = { shares: "orange", bonds: "aqua", gold: "grey" } as const;

function Card({ scenario }: { scenario: Scenario }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const start = useLearningChange<Run>();
  return (
    <article className="card" aria-label={scenario.name}>
      <h2>{scenario.name}</h2>
      <p className="muted">
        {scenario.kind === "simulated" ? "Invented story" : scenario.is_invented ? <Source value="simulated" /> : "Real prices"}, {scenario.total_weeks} weeks
      </p>
      <p>{scenario.description}</p>
      {scenario.plays > 0 && scenario.best_result !== null && (
        <p>
          <span className={`badge ${scenario.passed ? "badge-good" : ""}`}>{scenario.passed ? "Succeeded" : "Played"}</span>{" "}
          Best result {signed(scenario.best_result)}
        </p>
      )}
      <FormMessage error={start.error} />
      <button
        type="button" className="spaced" data-guide="scenario-play" disabled={start.isPending} aria-label={`Play ${scenario.name}`}
        onClick={() =>
          start.mutate({ path: `/scenarios/${scenario.id}/runs` }, {
            onSuccess: (run) => {
              queryClient.setQueryData(runKey(run.id), run);
              void navigate(`/learn/scenarios/${run.id}`);
            },
          })
        }
      >
        {scenario.open_run_id !== null ? "Continue" : scenario.plays > 0 ? "Play again" : "Play"}
      </button>
    </article>
  );
}

export function ScenariosPage() {
  const { data, error, isPending } = useScenarios();
  return (
    <LearnFrame
      title="Market scenarios"
      description="Live a difficult period week by week: share your money between shares, bonds, gold and cash, then see the news and the prices. These games do not touch your portfolios."
    >
      {isPending && <Loading />}
      <FormMessage error={error} />
      <div className="cards">{data?.map((scenario) => <Card key={scenario.id} scenario={scenario} />)}</div>
    </LearnFrame>
  );
}

const SAME: Split = { shares: 0.4, bonds: 0.3, gold: 0.1 };

function Decision({ run }: { run: Run }) {
  const queryClient = useQueryClient();
  const decide = useLearningChange<Run>("PUT");
  // Starts from the last choice: keeping it is a decision too.
  const [parts, setParts] = useState(() => {
    const last = run.splits.at(-1) ?? SAME;
    return Object.fromEntries(ASSET_LIST.map((name) => [name, Math.round(last[name] * 100)])) as Record<keyof Split, number>;
  });
  const cash = 100 - ASSET_LIST.reduce((total, name) => total + parts[name], 0);
  const week = run.weeks.length + 1;
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const body = Object.fromEntries(ASSET_LIST.map((name) => [name, parts[name] / 100]));
        decide.mutate({ path: `/scenarios/runs/${run.id}/weeks/${week}`, body }, {
          onSuccess: (next) => queryClient.setQueryData(runKey(run.id), next),
        });
      }}
    >
      <div className="row" data-guide="scenario-split">
        {ASSET_LIST.map((name) => (
          <label key={name} className="field">
            <span>{ASSETS[name]} (%)</span>
            <input
              type="number" min={0} max={100} step={1} required value={Number.isNaN(parts[name]) ? "" : parts[name]}
              onChange={(event) => setParts({ ...parts, [name]: event.target.valueAsNumber })}
            />
          </label>
        ))}
      </div>
      <p className={cash < 0 ? "message-bad" : undefined}>
        {cash < 0 ? `You use ${100 - cash}% of your money: 100% at most.` : `In cash: ${Number.isNaN(cash) ? "?" : cash}%`}
        {" "}<span className="muted">Each change costs {percent(run.cost_rate, 2)} of the amount moved.</span>
      </p>
      <FormMessage error={decide.error} />
      <button type="submit" data-guide="scenario-week" disabled={decide.isPending || !(cash >= 0)}>Live week {week}</button>
    </form>
  );
}

function Outcome({ run }: { run: Run }) {
  const { outcome } = run;
  if (!outcome) return null;
  const lines = [
    { label: "You", result: outcome.result, fall: outcome.largest_fall },
    { label: "Everything in shares, never sold", result: outcome.shares_only, fall: outcome.shares_largest_fall },
  ];
  return (
    <>
      <h2>Result</h2>
      <p>
        <span className={`badge ${outcome.passed ? "badge-good" : "badge-bad"}`}>{outcome.passed ? "Succeeded" : "Not succeeded"}</span>{" "}
        {outcome.shares_only < 0
          ? "The goal was to lose at most half of what the shares lost."
          : "The goal was to earn at least half of what the shares earned."}
        {run.first_day && run.last_day && (run.is_invented
          ? ` These weeks used simulated prices, dated ${formatDate(run.first_day)} to ${formatDate(run.last_day)}: the real ones are not available here.`
          : ` These weeks were real: ${formatDate(run.first_day)} to ${formatDate(run.last_day)}.`)}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Choice</th>
              <th scope="col" className="number">Return</th>
              <th scope="col" className="number">Largest fall</th>
            </tr>
          </thead>
          <tbody>
            {lines.map(({ label, result, fall }) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td className="number">{signed(result)}</td>
                <td className="number">{percent(fall)}</td>
              </tr>
            ))}
            <tr>
              <th scope="row">A third in each asset, never changed</th>
              <td className="number">{signed(outcome.equal_parts)}</td>
              <td />
            </tr>
          </tbody>
        </table>
      </div>
      <p className="muted">
        You paid {money(outcome.costs)} of costs. One result can be luck: compare several scenarios before you trust a habit.
      </p>
      <p><Link to="/learn/scenarios">Choose another scenario</Link></p>
    </>
  );
}

function Game({ run }: { run: Run }) {
  const start = run.values[0] ?? 1;
  const lines: WeekLine[] = [
    ...ASSET_LIST.map((name) => {
      let level = 100;
      return { label: ASSETS[name], tone: TONES[name], values: [100, ...run.weeks.map((week) => (level *= 1 + week[name]))] };
    }),
    { label: "Your money", tone: "blue", values: run.values.map((value) => (value / start) * 100) },
  ];
  const latest = run.weeks.at(-1);
  const seen = useRef(run.weeks.length);
  useEffect(() => {
    if (run.weeks.length > seen.current) report("scenario");
    seen.current = run.weeks.length;
  }, [run.weeks.length]);
  return (
    <>
      <p className="quote" role="status">
        <strong>{money(run.values.at(-1) ?? 0)}</strong> after {run.weeks.length} of {run.total_weeks} weeks
      </p>
      {latest && (
        <div className="notice" data-guide="scenario-news">
          <p><strong>Week {run.weeks.length}.</strong> {latest.headline}</p>
          <p>{ASSET_LIST.map((name) => `${ASSETS[name]} ${signed(latest[name])}`).join(", ")}</p>
        </div>
      )}
      {run.outcome ? <Outcome run={run} /> : <Decision key={run.weeks.length} run={run} />}
      {latest && (
        <>
          <WeekChart lines={lines} weeks={run.total_weeks} />
          <details open={run.outcome !== null}>
            <summary>Weeks and choices</summary>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Week</th>
                    {ASSET_LIST.map((name) => <th key={name} scope="col" className="number">{SHORT[name]} (your part)</th>)}
                    <th scope="col" className="number">Your money</th>
                    <th scope="col">News</th>
                  </tr>
                </thead>
                <tbody>
                  {run.weeks.map((week, index) => (
                    <tr key={index}>
                      <th scope="row">{index + 1}</th>
                      {ASSET_LIST.map((name) => (
                        <td key={name} className="number">{signed(week[name])} ({percent(run.splits[index]?.[name] ?? 0, 0)})</td>
                      ))}
                      <td className="number">{money(run.values[index + 1] ?? 0)}</td>
                      <td className="news-cell">{week.headline}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </>
  );
}

export function RunPage() {
  const { data, error, isPending } = useRun(Number(useParams().id));
  return (
    <LearnFrame title={data?.name ?? "Market scenario"} description={data?.description}>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && <Game run={data} />}
    </LearnFrame>
  );
}
