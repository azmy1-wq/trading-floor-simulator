import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { ConfirmButton, Loading, Page, Panel } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import {
  FACTOR_LIST, FACTORS, useGenerated, useOverview, useScenarioCommand, type Factor, type Scenario, type Shocks,
} from "./api";

const YEARS = [0, 1, 2];
const SEVERITIES = [["10", "The worst 1 year in 10"], ["20", "The worst 1 year in 20"], ["100", "The worst 1 year in 100"]];

/** What the form starts from. `id` is missing for a new scenario. */
interface Draft {
  id?: number;
  name: string;
  description: string;
  origin: "user" | "generated";
  is_public: boolean;
  shocks: Shocks;
}
const EMPTY: Draft = { name: "", description: "", origin: "user", is_public: false, shocks: {} };

function Fill({ onFill }: { onFill: (shocks: Shocks) => void }) {
  const generate = useGenerated();
  const [severity, setSeverity] = useState("20");
  const { data } = generate;
  return (
    <div className="card">
      <h3>Start from past crises</h3>
      <p className="muted">
        Fills growth, unemployment and interest rates with the average of the years when bad loans rose the most, in many
        countries. You can then change them.
      </p>
      <div className="row">
        <label className="field">
          <span>Severity</span>
          <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
            {SEVERITIES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <button
          type="button" className="secondary" disabled={generate.isPending}
          onClick={() => generate.mutate(severity, { onSuccess: ({ shocks }) => onFill(shocks) })}
        >
          Generate
        </button>
      </div>
      <FormMessage error={generate.error} />
      {data && (
        <p role="status">
          Average of {data.cases} years. Bad loans then rose by {data.npl_rise.toFixed(1)} points in one year.
          {data.is_synthetic && " These years are invented: the World Bank could not be reached."}
        </p>
      )}
    </div>
  );
}

function ScenarioForm({ draft, canShare, onDone }: { draft: Draft; canShare: boolean; onDone: () => void }) {
  // Each filling makes a new form with other starting values.
  const [filled, setFilled] = useState({ count: 0, shocks: draft.shocks, origin: draft.origin });
  const save = useScenarioCommand(onDone);
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const shocks: Shocks = {};
        for (const factor of FACTOR_LIST) {
          const sizes = YEARS.map((year) => Number(text(form, `${factor}.${year}`) || 0));
          if (sizes.some((size) => size > 0)) shocks[factor] = sizes;
        }
        save.mutate({
          id: draft.id,
          body: {
            name: text(form, "name"),
            description: text(form, "description"),
            shocks,
            is_public: draft.id === undefined ? form.get("is_public") === "on" : draft.is_public,
            origin: filled.origin,
          },
        });
      }}
    >
      <Field label="Name" name="name" required maxLength={100} defaultValue={draft.name} />
      <Field label="Description" name="description" maxLength={500} defaultValue={draft.description} />
      <Fill onFill={(shocks) => setFilled({ count: filled.count + 1, shocks, origin: "generated" })} />
      <div className="scroll" key={filled.count}>
        <table>
          <thead>
            <tr>
              <th scope="col">Shock</th>
              {YEARS.map((year) => <th scope="col" key={year}>Year {year + 1}</th>)}
            </tr>
          </thead>
          <tbody>
            {FACTOR_LIST.map((factor) => (
              <tr key={factor}>
                <th scope="row">
                  {FACTORS[factor].label}
                  <br />
                  <small className="muted">{FACTORS[factor].size}, {FACTORS[factor].max} at most</small>
                </th>
                {YEARS.map((year) => (
                  <td key={year}>
                    <input
                      className="size" type="number" name={`${factor}.${year}`} min={0} max={FACTORS[factor].max} step="any"
                      aria-label={`${FACTORS[factor].label}, year ${year + 1}`}
                      defaultValue={filled.shocks[factor]?.[year] ?? 0}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {canShare && draft.id === undefined && (
        <label><input type="checkbox" name="is_public" /> Share with every user</label>
      )}
      <FormMessage error={save.error} />
      <div className="actions">
        <button type="submit" disabled={save.isPending}>Save the scenario</button>
        <button type="button" className="secondary" onClick={onDone}>Cancel</button>
      </div>
    </form>
  );
}

function summary(shocks: Shocks): string {
  return (Object.entries(shocks) as [Factor, number[]][])
    .map(([factor, sizes]) => `${FACTORS[factor].label}: ${sizes.join(", ")}${FACTORS[factor].unit}`)
    .join(". ");
}

export function ScenariosPage() {
  const { can } = useAuth();
  const { data, error, isPending } = useOverview();
  const [draft, setDraft] = useState<Draft | null>(null);
  const remove = useScenarioCommand(() => undefined);
  const canChange = (scenario: Scenario) => !scenario.is_public || can("stress.manage");
  return (
    <Page
      title="Stress scenarios"
      description="A scenario gives the size of up to seven shocks for each of three years. Several shocks can happen together."
      actions={
        <>
          <Link className="button secondary" to="/stress">Back to the stress tests</Link>
          {!draft && <button type="button" onClick={() => setDraft(EMPTY)}>New scenario</button>}
        </>
      }
    >
      {draft && (
        <Panel title={draft.id === undefined ? "New scenario" : `Change “${draft.name}”`}>
          <ScenarioForm key={draft.id ?? "new"} draft={draft} canShare={can("stress.manage")} onDone={() => setDraft(null)} />
        </Panel>
      )}
      {isPending && <Loading />}
      <FormMessage error={error ?? remove.error} />
      {data && (
        <div className="scroll spaced">
          <table>
            <thead>
              <tr>
                <th scope="col">Scenario</th>
                <th scope="col">Shocks in years 1, 2 and 3</th>
                <th scope="col">For</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.scenarios.map((scenario) => (
                <tr key={scenario.id}>
                  <th scope="row">
                    {scenario.name}
                    <br />
                    <small className="muted">{scenario.description}</small>
                  </th>
                  <td>{summary(scenario.shocks)}</td>
                  <td>{scenario.is_public ? "Everyone" : "You"}</td>
                  <td className="actions">
                    <button
                      type="button" className="secondary" aria-label={`Copy ${scenario.name}`}
                      onClick={() => setDraft({ ...EMPTY, description: scenario.description, shocks: scenario.shocks, name: `${scenario.name} (copy)`.slice(0, 100) })}
                    >
                      Copy
                    </button>
                    {canChange(scenario) && (
                      <>
                        <button
                          type="button" className="secondary" aria-label={`Change ${scenario.name}`}
                          onClick={() => setDraft({ ...scenario, origin: "user" })}
                        >
                          Change
                        </button>
                        <ConfirmButton
                          label="Delete" name={`Delete ${scenario.name}`} question={`Delete “${scenario.name}”?`}
                          disabled={remove.isPending} onConfirm={() => remove.mutate({ id: scenario.id })}
                        >
                          Saved tests keep their results.
                        </ConfirmButton>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Page>
  );
}
