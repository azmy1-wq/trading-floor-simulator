import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Source } from "../market/format";
import { percent } from "../portfolio/format";
import {
  CATEGORIES, useDeleteTest, useOverview, useRunTest, useSavedTests, useStressTest, type BadLoanModel, type Bank,
  type Category, type Overview,
} from "./api";
import { Results } from "./Results";

function Choice({ checked, label, note, onChange }: {
  checked: boolean;
  label: string;
  note: string;
  onChange: (on: boolean) => void;
}) {
  return (
    <div>
      <label>
        <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} /> {label}
      </label>
      <br />
      <small className="muted">{note}</small>
    </div>
  );
}

const toggle = (list: number[], id: number, on: boolean) => (on ? [...list, id] : list.filter((item) => item !== id));

export function ModelNote({ model }: { model: BadLoanModel }) {
  return (
    <p className={model.is_synthetic || !model.is_useful ? "notice" : "muted"}>
      {model.is_synthetic
        ? "The model of bad loans learned from invented countries, because the World Bank could not be reached. Use the results only to see how the tool works. "
        : `The model of bad loans learned from the yearly figures of ${model.countries} countries (World Bank). `}
      {!model.is_useful && "In its tests, it was not better than supposing that bad loans do not change. "}
      Its usual error one year ahead is {model.error.toFixed(1)} points. <Link to="/models">How the model is judged</Link>
    </p>
  );
}

function NewTest({ overview }: { overview: Overview }) {
  const navigate = useNavigate();
  const run = useRunTest((id) => void navigate(`/stress/${id}`));
  const [banks, setBanks] = useState(() => overview.banks.map(({ id }) => id));
  const [scenarios, setScenarios] = useState(() =>
    overview.scenarios.filter(({ is_public }) => is_public).map(({ id }) => id),
  );
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        // A scenario may have been deleted since the page was opened.
        const known = overview.scenarios.map(({ id }) => id).filter((id) => scenarios.includes(id));
        run.mutate({ bank_ids: banks, scenario_ids: known });
      }}
    >
      <div className="cards panels">
        <fieldset className="card">
          <legend>Banks</legend>
          {(Object.keys(CATEGORIES) as Category[]).map((category) => (
            <div key={category} className="choice-list">
              <strong>{CATEGORIES[category]}</strong>
              {overview.banks.filter((bank) => bank.category === category).map((bank) => (
                <Choice
                  key={bank.id} label={bank.name} checked={banks.includes(bank.id)}
                  note={bank.is_synthetic ? "Invented bank" : `Accounts of ${bank.fiscal_year}`}
                  onChange={(on) => setBanks(toggle(banks, bank.id, on))}
                />
              ))}
            </div>
          ))}
        </fieldset>
        <fieldset className="card">
          <legend>Scenarios</legend>
          <div className="choice-list">
            {overview.scenarios.map(({ id, name, description, is_public }) => (
              <Choice
                key={id} label={is_public ? name : `${name} (yours)`} note={description} checked={scenarios.includes(id)}
                onChange={(on) => setScenarios(toggle(scenarios, id, on))}
              />
            ))}
          </div>
          <p><Link to="/stress/scenarios">See, create or change scenarios</Link></p>
        </fieldset>
      </div>
      <FormMessage error={run.error} />
      {!overview.model && <p role="status">The model of bad loans is being trained. This takes a minute after the first data import.</p>}
      <button
        type="submit"
        disabled={run.isPending || !overview.model || banks.length === 0 || scenarios.length === 0}
      >
        {run.isPending ? "Testing…" : "Run the stress test"}
      </button>
    </form>
  );
}

const amount = (value: number | undefined) => (value ?? 0).toLocaleString("en-US", { maximumFractionDigits: 0 });
const FIGURES: [name: string, label: string, show: (value: number | undefined) => string][] = [
  ["total_assets", "Total assets", amount],
  ["gross_financing", "Loans and financing", amount],
  ["npl_ratio", "Bad loan ratio", (value) => percent(value ?? 0)],
  ["deposits", "Deposits", amount],
  ["investment_accounts", "Of which share profits and losses", amount],
  ["equities", "Shares held", amount],
  ["fixed_income", "Bonds held", amount],
  ["duration", "Duration of the bonds (years)", amount],
  ["total_capital", "Total capital", amount],
  ["risk_weighted_assets", "Risk-weighted assets", amount],
  ["operating_income", "Yearly income", amount],
  ["net_income", "Yearly profit", amount],
  ["floating_share", "Loans that follow interest rates", (value) => percent(value ?? 0, 0)],
];

function BankTable({ banks }: { banks: Bank[] }) {
  return (
    <details>
      <summary>Figures of the banks and their sources</summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Millions of TND</th>
              {banks.map((bank) => (
                <th scope="col" key={bank.id} className="number">
                  {bank.name} {bank.is_synthetic && <Source value="simulated" />}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {FIGURES.map(([name, label, show]) => (
              <tr key={name}>
                <th scope="row">{label}</th>
                {banks.map((bank) => (
                  <td key={bank.id} className="number">
                    {show(bank.figures[name])}{bank.estimated.includes(name) && " *"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">* Estimated for this project: the bank does not publish this figure in the documents used.</p>
      <ul>
        {banks.map((bank) => <li key={bank.id}><strong>{bank.name}</strong>: {bank.data_source}</li>)}
      </ul>
    </details>
  );
}

function Saved() {
  const navigate = useNavigate();
  const current = Number(useParams().id);
  const saved = useSavedTests();
  const remove = useDeleteTest(async (id) => {
    if (id === current) await navigate("/stress");
  });
  if (saved.isPending) return <p role="status">Loading…</p>;
  return (
    <>
      <FormMessage error={saved.error ?? remove.error} />
      {saved.data?.length === 0 && <p>None yet. Each test you run is kept here.</p>}
      {saved.data && saved.data.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Run on</th>
                <th scope="col">Banks</th>
                <th scope="col">Scenarios</th>
                <th scope="col">Delete</th>
              </tr>
            </thead>
            <tbody>
              {saved.data.map((test) => {
                const date = new Date(test.created_at).toLocaleString("en-GB");
                return (
                  <tr key={test.id}>
                    <th scope="row" className="nowrap"><Link to={`/stress/${test.id}`}>{date}</Link></th>
                    <td>{test.banks.join(", ")}</td>
                    <td>{test.scenarios.join(", ")}</td>
                    <td>
                      <button
                        type="button" className="secondary" disabled={remove.isPending}
                        aria-label={`Delete the stress test of ${date}`} onClick={() => remove.mutate(test.id)}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function Opened({ id }: { id: number }) {
  const test = useStressTest(id);
  if (test.isPending) return <p role="status">Loading…</p>;
  if (!test.data) return <FormMessage error={test.error} />;
  return (
    <>
      <ModelNote model={test.data.model} />
      <Results key={id} test={test.data} />
      <BankTable banks={test.data.bank_details} />
    </>
  );
}

export function StressPage() {
  const { id } = useParams();
  const overview = useOverview();
  return (
    <section>
      <h1>Bank stress tests</h1>
      <p className="muted">
        What happens to a bank in three bad years? Each bank goes through each scenario, year after year.
      </p>
      <p className="notice">
        A student exercise on public figures, with a simplified calculation and several estimates. It says nothing about the
        real soundness of a bank.
      </p>
      {id !== undefined && <Opened id={Number(id)} />}
      <h2>New test</h2>
      {overview.isPending && <p role="status">Loading…</p>}
      <FormMessage error={overview.error} />
      {overview.data && (
        <>
          {id === undefined && overview.data.model && <ModelNote model={overview.data.model} />}
          <NewTest overview={overview.data} />
          {id === undefined && <BankTable banks={overview.data.banks} />}
        </>
      )}
      <h2>Saved tests</h2>
      <Saved />
    </section>
  );
}
