import { useState } from "react";
import { FormMessage } from "../../lib/forms";
import { percent } from "../portfolio/format";
import {
  BUSINESS_MODEL, CATEGORIES, CAUSES, FACTORS, GROUPS, impact, INDICATOR_LIST, INDICATORS, LEVELS, points, share, signed, useDifference,
  type Bank, type Category, type Cause, type Factor, type Group, type Level, type Run, type StressTest,
} from "./api";
import { Effect, Effects } from "./Effects";
import { PathChart } from "./PathChart";

const average = (values: number[]) => values.reduce((total, value) => total + value, 0) / values.length;

function LevelBadge({ level }: { level: Level }) {
  return <span className={LEVELS[level].style}>{LEVELS[level].label}</span>;
}

function Pick({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: [value: string, label: string][];
  onChange: (value: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select>
    </label>
  );
}

/** Every bank under every scenario. A cell opens its details. */
function Matrix({ test, chosen, onChoose }: { test: StressTest; chosen: Run; onChoose: (run: Run) => void }) {
  return (
    <div className="scroll">
      <table className="dense">
        <thead>
          <tr>
            <th scope="col">Bank</th>
            <th scope="col" className="number">Today</th>
            <th scope="col" className="number">No shocks</th>
            {test.scenarios.map((scenario) => <th scope="col" key={scenario}>{scenario}</th>)}
          </tr>
        </thead>
        <tbody>
          {test.bank_details.map((bank) => {
            const runs = test.runs.filter((run) => run.bank_id === bank.id);
            return (
              <tr key={bank.id}>
                <th scope="row">
                  {bank.name}
                  <br />
                  <small className="muted">{CATEGORIES[bank.category]}</small>
                </th>
                <td className="number">{share(runs[0]?.stressed[0]?.capital_ratio)}</td>
                <td className="number">{share(runs[0]?.baseline.at(-1)?.capital_ratio)}</td>
                {runs.map((run) => (
                  <td key={run.id}>
                    <button
                      type="button" className="cell" aria-pressed={run === chosen}
                      aria-label={`${bank.name}, ${run.scenario}: ${share(run.stressed.at(-1)?.capital_ratio)}, ${LEVELS[run.resilience_level].label}`}
                      onClick={() => onChoose(run)}
                    >
                      <strong>{share(run.stressed.at(-1)?.capital_ratio)}</strong>
                      <LevelBadge level={run.resilience_level} />
                    </button>
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Average reaction of the two categories to each scenario. */
function CategoryComparison({ test, indicator }: { test: StressTest; indicator: string }) {
  const { label, isRiseGood } = INDICATORS[indicator]!;
  const categories = (Object.keys(CATEGORIES) as Category[]).filter((category) =>
    test.bank_details.some((bank) => bank.category === category),
  );
  const members = (category: Category) =>
    new Set(test.bank_details.filter((bank) => bank.category === category).map(({ id }) => id));
  const rows = test.scenarios.map((scenario) => ({
    scenario,
    impacts: categories.map((category) => {
      const ids = members(category);
      return average(
        test.runs.filter((run) => run.scenario === scenario && ids.has(run.bank_id)).map((run) => impact(run, indicator)),
      );
    }),
  }));
  const largest = Math.max(...rows.flatMap(({ impacts }) => impacts.map(Math.abs)));
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">{label}, change after 3 years</th>
            {categories.map((category) => (
              <th scope="col" key={category}>{CATEGORIES[category]} ({members(category).size})</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ scenario, impacts }) => (
            <tr key={scenario}>
              <th scope="row">{scenario}</th>
              {impacts.map((value, index) => (
                <td key={categories[index]} className="effect">
                  <Effect value={value} largest={largest} isRiseGood={isRiseGood} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** One bank: what each scenario does to each indicator. */
function ScenarioImpacts({ runs, indicators }: { runs: Run[]; indicators: string[] }) {
  return (
    <div className="scroll">
      <table className="dense">
        <thead>
          <tr>
            <th scope="col">Indicator</th>
            {runs.map((run) => <th scope="col" key={run.id}>{run.scenario}</th>)}
          </tr>
        </thead>
        <tbody>
          {indicators.map((indicator) => (
            <tr key={indicator}>
              <th scope="row">{INDICATORS[indicator]?.label}</th>
              {runs.map((run) => {
                const value = impact(run, indicator);
                const text = signed(value);
                const tone = text === "0.0" ? "muted" : value > 0 === INDICATORS[indicator]?.isRiseGood ? "up" : "down";
                return <td key={run.id} className="nowrap"><span className={tone}>{text}</span></td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function BeforeAfter({ run, indicators }: { run: Run; indicators: string[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Indicator</th>
            <th scope="col" className="number">Today</th>
            <th scope="col" className="number">Year 3 without shocks</th>
            <th scope="col" className="number">Year 3 with shocks</th>
            <th scope="col" className="number">Effect of the scenario</th>
          </tr>
        </thead>
        <tbody>
          {indicators.map((indicator) => (
            <tr key={indicator}>
              <th scope="row">{INDICATORS[indicator]?.label}</th>
              <td className="number">{share(run.baseline[0]?.[indicator])}</td>
              <td className="number">{share(run.baseline.at(-1)?.[indicator])}</td>
              <td className="number">{share(run.stressed.at(-1)?.[indicator])}</td>
              <td className="number">{points(impact(run, indicator))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Losses({ run, bank }: { run: Run; bank: Bank }) {
  const causes = Object.keys(CAUSES) as Cause[];
  const total = causes.reduce((sum, cause) => sum + run.losses[cause], 0);
  const amount = (value: number) =>
    `${value.toLocaleString("en-US", { maximumFractionDigits: 0 })} million ${bank.currency}`;
  return (
    <>
      <p>
        In three years the bank loses {amount(total)} more than without shocks, before tax. This is{" "}
        {percent(total / (bank.figures.total_capital ?? 1), 0)} of its capital today.
        {run.losses.depositors > 0 &&
          ` Its depositors, who share the losses, also give up ${amount(run.losses.depositors)} of their profit.`}
      </p>
      {total > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Where the losses come from</th>
                <th scope="col">Share of the total</th>
                <th scope="col" className="number">Amount</th>
              </tr>
            </thead>
            <tbody>
              {causes.toSorted((a, b) => run.losses[b] - run.losses[a]).map((cause) => (
                <tr key={cause}>
                  <th scope="row">{CAUSES[cause]}</th>
                  <td className="effect">
                    <span className="bar" aria-hidden="true">
                      <span style={{ width: `${(run.losses[cause] / total) * 100}%` }} />
                    </span>
                    <span>{percent(run.losses[cause] / total, 0)}</span>
                  </td>
                  <td className="number">{amount(run.losses[cause])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

/** In words: the weakest moment, and how far the bank is from its limit. */
function Verdict({ run, test }: { run: Run; test: StressTest }) {
  const { capital_minimum, tier1_minimum } = test.assumptions;
  const broken = run.stressed.findIndex(
    (year, index) => index > 0 && ((year.capital_ratio ?? 0) < capital_minimum || (year.tier1_ratio ?? 0) < tier1_minimum),
  );
  const brokenRatio = (run.stressed[broken]?.capital_ratio ?? 0) < capital_minimum ? "total" : "Tier 1";
  const worst = [...run.contributions].sort((a, b) => (a.effects.capital_ratio ?? 0) - (b.effects.capital_ratio ?? 0));
  const [first, second] = worst.filter(({ effects }) => (effects.capital_ratio ?? 0) < -0.0005);
  const name = (factor: Factor) => FACTORS[factor].label.toLowerCase();
  return (
    <p>
      <LevelBadge level={run.resilience_level} />{" "}
      {broken > 0
        ? `The ${brokenRatio} capital ratio falls below its minimum in year ${broken}. `
        : "Both capital ratios stay above their minimum for three years. "}
      {first && `The main weakness is: ${name(first.factor)}${second ? `, then: ${name(second.factor)}` : ""}. `}
      {run.breaking_point === null && "Even ten times stronger, this scenario would not bring the bank below the minimum."}
      {run.breaking_point === 0 && "The bank is below the minimum even without shocks."}
      {run.breaking_point !== null && run.breaking_point > 0 &&
        `The bank reaches the minimum when every shock is multiplied by ${run.breaking_point.toFixed(2)}.`}
    </p>
  );
}

function Why({ run, indicator }: { run: Run; indicator: string }) {
  const { label, isRiseGood } = INDICATORS[indicator]!;
  return (
    <>
      <Effects
        title={label}
        isRiseGood={isRiseGood}
        start={{ label: "Year 3 without shocks", value: share(run.baseline.at(-1)?.[indicator]) }}
        end={{ label: "Year 3 with shocks", value: share(run.stressed.at(-1)?.[indicator]) }}
        rows={run.contributions.map(({ factor, effects }) => ({
          key: factor, label: FACTORS[factor].label, value: effects[indicator] ?? 0,
        }))}
      />
      <p className="muted">
        Method: exact Shapley values. The test is calculated again for every combination of shocks, and each shock receives
        its average effect. The effects add up exactly to the difference. They explain this calculation, not the real world.
      </p>
    </>
  );
}

function WhyDifferent({ test, scenario, bank }: { test: StressTest; scenario: string; bank: Bank }) {
  const categories = (Object.keys(CATEGORIES) as Category[]).filter((category) =>
    test.bank_details.some((item) => item.category === category),
  );
  const options: [string, string][] = [
    ...categories.map((category): [string, string] => [category, `Average ${CATEGORIES[category].toLowerCase()} bank`]),
    ...test.bank_details.map((item): [string, string] => [String(item.id), item.name]),
  ];
  const other = categories.find((category) => category !== bank.category) ?? bank.category;
  const [first, setFirst] = useState(String(bank.id));
  const [second, setSecond] = useState<string>(other);
  const { data, error } = useDifference(test.id, scenario, first, second);
  const isAverage = categories.some((category) => category === first || category === second);
  const model = data?.effects.filter(({ group }) => BUSINESS_MODEL.includes(group)).reduce((sum, { effect }) => sum + effect, 0);
  return (
    <>
      <div className="row">
        <Pick label="This bank" value={first} options={options} onChange={setFirst} />
        <Pick label="compared with" value={second} options={options} onChange={setSecond} />
      </div>
      <FormMessage error={error} />
      {first === second && <p>Choose two different banks.</p>}
      {first !== second && data && (
        <>
          <p>
            “{data.scenario}” changes the total capital ratio of {data.first} by <strong>{points(data.first_impact)}</strong>,
            and that of {data.second} by <strong>{points(data.second_impact)}</strong>.
          </p>
          <Effects
            title="Reason of the difference"
            isRiseGood
            start={{ label: `Impact on ${data.second}`, value: points(data.second_impact) }}
            end={{ label: `Impact on ${data.first}`, value: points(data.first_impact) }}
            rows={data.effects.map(({ group, effect }) => ({ key: group, label: GROUPS[group as Group], value: effect }))}
          />
          <p>
            The three parts of the business model give <strong>{points(model ?? 0)}</strong> together. They can cancel each
            other out: sharing losses with depositors protects a bank, while partnerships lose value with the markets.
          </p>
          {isAverage && test.bank_details.some((item) => item.is_synthetic) && (
            <p className="muted">
              The average includes the invented bank, the only one with partnerships. Compare two real banks to leave it out.
            </p>
          )}
          <p className="muted">
            Red: this characteristic makes the impact worse for {data.first}. Banks are first brought to the same size, then
            their characteristics are exchanged one group at a time, in every order.
          </p>
        </>
      )}
    </>
  );
}

export function Results({ test }: { test: StressTest }) {
  const [chosen, setChosen] = useState(
    () => test.runs.find((run) => run.scenario === test.scenarios.at(-1)) ?? test.runs[0]!,
  );
  const [indicator, setIndicator] = useState("capital_ratio");
  const bank = test.bank_details.find(({ id }) => id === chosen.bank_id)!;
  const select = (bankId: number, scenario: string) => {
    const run = test.runs.find((item) => item.bank_id === bankId && item.scenario === scenario);
    if (run) setChosen(run);
  };
  // Some indicators exist for one category only.
  const indicators = INDICATOR_LIST.filter((name) => chosen.stressed[0]?.[name] !== undefined);
  const shown = indicators.includes(indicator) ? indicator : "capital_ratio";
  const minimum = { capital_ratio: test.assumptions.capital_minimum, tier1_ratio: test.assumptions.tier1_minimum }[shown];
  const hasBoth = new Set(test.bank_details.map(({ category }) => category)).size === 2;
  return (
    <>
      <h2>Total capital ratio after three years</h2>
      <p className="muted">
        Minimum: {percent(test.assumptions.capital_minimum)} in total and {percent(test.assumptions.tier1_minimum)} of Tier 1
        capital. “Fragile”: less than 2.5 points above one of them at some moment. Choose a cell to see its details.
      </p>
      <p className="muted">
        Compare each scenario with “No shocks”, not with today: in three years without shocks, a bank keeps half of its profit,
        so its capital grows.
      </p>
      <Matrix test={test} chosen={chosen} onChoose={setChosen} />
      <div className="row spaced">
        <Pick
          label="Bank" value={String(bank.id)}
          options={test.bank_details.map(({ id, name }) => [String(id), name])}
          onChange={(id) => select(Number(id), chosen.scenario)}
        />
        <Pick
          label="Scenario" value={chosen.scenario}
          options={test.scenarios.map((name) => [name, name])}
          onChange={(name) => select(chosen.bank_id, name)}
        />
        <Pick
          label="Indicator" value={shown}
          options={indicators.map((name) => [name, INDICATORS[name]?.label ?? name])}
          onChange={setIndicator}
        />
      </div>
      <h2>{bank.name}, “{chosen.scenario}”</h2>
      <Verdict run={chosen} test={test} />
      <div className="card">
        <h3>{INDICATORS[shown]?.label}</h3>
        <PathChart run={chosen} indicator={shown} minimum={minimum} />
      </div>
      <h3>Before and after</h3>
      <BeforeAfter run={chosen} indicators={indicators} />
      <h3>Estimated losses</h3>
      <Losses run={chosen} bank={bank} />
      <h2>Why this result?</h2>
      <Why run={chosen} indicator={shown} />
      {test.bank_details.length > 1 && (
        <>
          <h2>Why do two banks react differently?</h2>
          <WhyDifferent key={`${chosen.id}`} test={test} scenario={chosen.scenario} bank={bank} />
        </>
      )}
      {hasBoth && (
        <>
          <h2>Conventional and non-conventional banks</h2>
          <p className="muted">Average change of the banks of each category, caused by each scenario. The number of banks is in brackets.</p>
          <CategoryComparison test={test} indicator={shown === "shared_capital_ratio" ? "capital_ratio" : shown} />
        </>
      )}
      <h2>Every scenario on every indicator: {bank.name}</h2>
      <p className="muted">Change after three years, in points, against the same bank without shocks. Red is bad for the bank, blue is good.</p>
      <ScenarioImpacts runs={test.runs.filter((run) => run.bank_id === bank.id)} indicators={indicators} />
    </>
  );
}
