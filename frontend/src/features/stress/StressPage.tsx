import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { moment } from "../../lib/dates";
import { FormMessage } from "../../lib/forms";
import { About, ConfirmButton, Empty, Loading, Page, Panel } from "../../lib/ui";
import { BankTable } from "./BankTable";
import {
  CATEGORIES, useDeleteTest, useOverview, useRunTest, useSavedTests, useStressTest, type BadLoanModel,
  type Category, type Overview,
} from "./api";
import { report } from "../guide/signals";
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
  const run = useRunTest((id) => {
    report("stress");
    void navigate(`/stress/${id}`);
  });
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
        type="submit" data-guide="stress-run"
        disabled={run.isPending || !overview.model || banks.length === 0 || scenarios.length === 0}
      >
        {run.isPending ? "Testing…" : "Run the stress test"}
      </button>
    </form>
  );
}

function Saved() {
  const navigate = useNavigate();
  const current = Number(useParams().id);
  const saved = useSavedTests();
  const remove = useDeleteTest(async (id) => {
    if (id === current) await navigate("/stress");
  });
  if (saved.isPending) return <Loading />;
  return (
    <>
      <FormMessage error={saved.error ?? remove.error} />
      {saved.data?.length === 0 && <Empty title="No test yet">Each test you run is kept here.</Empty>}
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
                const date = moment(test.created_at);
                return (
                  <tr key={test.id}>
                    <th scope="row" className="nowrap"><Link to={`/stress/${test.id}`}>{date}</Link></th>
                    <td>{test.banks.join(", ")}</td>
                    <td>{test.scenarios.join(", ")}</td>
                    <td>
                      <ConfirmButton
                        label="Delete" name={`Delete the stress test of ${date}`} question="Delete this stress test?"
                        disabled={remove.isPending} onConfirm={() => remove.mutate(test.id)}
                      >
                        Its results are lost. You can run the same test again.
                      </ConfirmButton>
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
  if (test.isPending) return <Loading />;
  if (!test.data) return <FormMessage error={test.error} />;
  return (
    <>
      <ModelNote model={test.data.model} />
      <div data-guide="stress-result"><Results key={id} test={test.data} /></div>
      <BankTable banks={test.data.bank_details} />
    </>
  );
}

export function StressPage() {
  const { id } = useParams();
  const overview = useOverview();
  return (
    <Page
      title="Bank stress tests" description="What happens to a bank in three bad years?"
      actions={<Link className="button secondary" to="/stress/scenarios">Scenarios</Link>}
    >
      <About
        items={[
          { title: "Input", text: "Public accounts of four Tunisian banks, two invented banks to compare the business models, and up to seven shocks." },
          { title: "Output", text: "Capital, bad loans and profit of each bank over three years, and the shock that costs most." },
          { title: "Evaluation", text: "The model of bad loans is tested on years it did not learn from. Its usual error is shown with each test." },
          { title: "Limits", text: "Simplified calculation. Figures that a bank does not publish are estimated, and marked with a star." },
        ]}
      />
      <p className="notice">
        A student exercise. It says nothing about the real soundness of a bank.
      </p>
      {id !== undefined && <Opened id={Number(id)} />}
      <Panel title="New test">
        {overview.isPending && <Loading />}
        <FormMessage error={overview.error} />
        {overview.data && (
          <>
            {id === undefined && overview.data.model && <ModelNote model={overview.data.model} />}
            <NewTest overview={overview.data} />
            {id === undefined && <BankTable banks={overview.data.banks} />}
          </>
        )}
      </Panel>
      <Panel title="Saved tests"><Saved /></Panel>
    </Page>
  );
}
