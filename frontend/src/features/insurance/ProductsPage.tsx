import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { ConfirmButton, Empty, Panel } from "../../lib/ui";
import { formatDate } from "../market/format";
import { percent } from "../portfolio/format";
import { euros, useCommand, whole, type Overview, type PricingModel, type Product, type ProductBody, type VariableName } from "./api";
import { DataNote, InsurancePage } from "./Common";
import { Margins } from "./Margins";
import { ModelDetails } from "./ModelDetails";

function NewModel({ overview, onCreated }: { overview: Overview; onCreated: (model: PricingModel) => void }) {
  const create = useCommand<PricingModel>(onCreated);
  const [chosen, setChosen] = useState<VariableName[]>(overview.variables.map(({ name }) => name));
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        create.mutate({ path: "models", body: { name: text(new FormData(event.currentTarget), "name"), variables: chosen } });
      }}
    >
      <Field label="Name of the model" name="name" required maxLength={100} defaultValue="All variables" />
      <fieldset>
        <legend>What the price may depend on</legend>
        <div className="choice-list">
          {overview.variables.map(({ name, label }) => (
            <label key={name}>
              <input
                type="checkbox" checked={chosen.includes(name)}
                onChange={(event) => setChosen(event.target.checked ? [...chosen, name] : chosen.filter((item) => item !== name))}
              />{" "}
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <FormMessage error={create.error} />
      <button type="submit" data-guide="model-train" disabled={create.isPending || !overview.data || chosen.length === 0}>
        {create.isPending ? "Training…" : "Train the model"}
      </button>
    </form>
  );
}

const share = (form: FormData, name: string) => Number(text(form, name)) / 100;
/** 0.07 × 100 is 7.000000000000001 for a computer. */
const shown = (value: number) => Number((value * 100).toFixed(3));

function ProductForm({ product, models, onDone }: { product?: Product; models: PricingModel[]; onDone: () => void }) {
  const save = useCommand(onDone);
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const limit = text(form, "coverage_limit");
        const body: ProductBody = {
          name: text(form, "name"),
          model_id: Number(text(form, "model_id")),
          months: Number(text(form, "months")),
          deductible: Number(text(form, "deductible")),
          coverage_limit: limit === "" ? null : Number(limit),
          safety: share(form, "safety"),
          expenses: share(form, "expenses"),
          profit: share(form, "profit"),
        };
        save.mutate(product ? { method: "PUT", path: `products/${product.id}`, body } : { path: "products", body });
      }}
    >
      <div className="cards choices">
        <Field label="Name of the product" name="name" required maxLength={100} defaultValue={product?.name ?? "Motor liability"} />
        <label className="field">
          <span>Pricing model</span>
          <select name="model_id" defaultValue={product?.model_id ?? models[0]?.id}>
            {models.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <Field label="Duration (months)" name="months" type="number" required min={1} max={12} defaultValue={product?.months ?? 12} />
        <Field
          label="Deductible (€)" name="deductible" type="number" required min={0} max={10000} step="any"
          defaultValue={product?.deductible ?? 0} hint="Left to the client on each claim"
        />
        <Field
          label="Limit per claim (€)" name="coverage_limit" type="number" min={1} step="any"
          defaultValue={product?.coverage_limit ?? ""} hint="Empty: no limit"
        />
        <Field
          label="Safety loading (%)" name="safety" type="number" required min={0} max={50} step="any"
          defaultValue={shown(product?.safety ?? 0.05)} hint="Added to the expected claims"
        />
        <Field
          label="Expenses (%)" name="expenses" type="number" required min={0} max={50} step="any"
          defaultValue={shown(product?.expenses ?? 0.2)} hint="Share of the premium"
        />
        <Field
          label="Profit (%)" name="profit" type="number" required min={0} max={30} step="any"
          defaultValue={shown(product?.profit ?? 0.05)} hint="Share of the premium"
        />
      </div>
      <FormMessage error={save.error} />
      <div className="actions">
        <button type="submit" data-guide={product ? undefined : "product-save"} disabled={save.isPending || models.length === 0}>Save the product</button>
        {product && <button type="button" className="secondary" onClick={onDone}>Cancel</button>}
      </div>
    </form>
  );
}

function Content({ overview }: { overview: Overview }) {
  const { models, products, variables } = overview;
  const remove = useCommand();
  const [opened, setOpened] = useState<number>();
  const [margin, setMargin] = useState<number>();
  const [changed, setChanged] = useState<number>();
  const model = models.find(({ id }) => id === opened) ?? models[0];
  const product = products.find(({ id }) => id === margin) ?? products[0];
  const draft = products.find(({ id }) => id === changed);
  const names = new Map(variables.map(({ name, label }) => [name, label]));
  return (
    <>
      <DataNote data={overview.data} />
      <FormMessage error={remove.error} />
      <Panel title="1. Pricing models">
        <p className="muted">
          A model learns two things from past contracts: how often claims happen, and what they cost. Train two of them with
          different variables and compare.
        </p>
        <NewModel overview={overview} onCreated={({ id }) => setOpened(id)} />
        {model && (
          <>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Model</th>
                    <th scope="col">Depends on</th>
                    <th scope="col" className="number">Claims expected / observed</th>
                    <th scope="col" className="number">Differences explained</th>
                    <th scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map(({ id, name, created_at, is_synthetic, metrics, tariff }) => (
                    <tr key={id}>
                      <th scope="row">
                        {name} {is_synthetic && <span className="badge badge-warn">Invented data</span>}
                        <br />
                        <small className="muted">{formatDate(created_at)}</small>
                      </th>
                      <td>{(Object.keys(tariff.frequency_factors) as VariableName[]).map((item) => names.get(item)).join(", ")}</td>
                      <td className="number">{whole(metrics.expected_claims)} / {whole(metrics.observed_claims)}</td>
                      <td className="number">{percent(metrics.explained)}</td>
                      <td className="actions">
                        <button type="button" className="secondary" aria-pressed={id === model.id} aria-label={`Details of ${name}`} onClick={() => setOpened(id)}>
                          Details
                        </button>
                        <ConfirmButton
                          label="Delete" name={`Delete ${name}`} question={`Delete “${name}”?`} disabled={remove.isPending}
                          onConfirm={() => remove.mutate({ method: "DELETE", path: `models/${id}` })}
                        >
                          A model used by a product cannot be deleted: delete the product first.
                        </ConfirmButton>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ModelDetails model={model} variables={variables} />
          </>
        )}
      </Panel>
      <Panel title="2. Products">
        <p className="muted">A product adds the terms of the contract and the insurer’s own costs to a model.</p>
        {models.length === 0 ? (
          <Empty title="No pricing model yet">Train a model above, then build a product on it.</Empty>
        ) : (
          <>
            {draft && <h3>Change “{draft.name}”</h3>}
            <ProductForm key={draft?.id ?? `new-${products.length}`} product={draft} models={models} onDone={() => setChanged(undefined)} />
          </>
        )}
        {product && (
          <>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Product</th>
                    <th scope="col">Model</th>
                    <th scope="col">Terms</th>
                    <th scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {products.map((item) => (
                    <tr key={item.id}>
                      <th scope="row">{item.name}</th>
                      <td>{models.find(({ id }) => id === item.model_id)?.name}</td>
                      <td>
                        {item.months} months, deductible {euros(item.deductible)},{" "}
                        {item.coverage_limit === null ? "no limit" : `limit ${euros(item.coverage_limit)}`}, safety {percent(item.safety)},
                        expenses {percent(item.expenses)}, profit {percent(item.profit)}
                      </td>
                      <td className="actions">
                        <button type="button" className="secondary" aria-pressed={item.id === product.id} aria-label={`Margin of ${item.name}`} onClick={() => setMargin(item.id)}>
                          Margin
                        </button>
                        <button type="button" className="secondary" aria-label={`Change ${item.name}`} onClick={() => setChanged(item.id)}>
                          Change
                        </button>
                        <ConfirmButton
                          label="Delete" name={`Delete ${item.name} and its quotes`} question={`Delete “${item.name}”?`} disabled={remove.isPending}
                          onConfirm={() => remove.mutate({ method: "DELETE", path: `products/${item.id}` })}
                        >
                          The premiums calculated with it are deleted too.
                        </ConfirmButton>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p><Link to="/insurance/quotes" data-guide="quote-link">Calculate the premium of a driver</Link></p>
            <Margins key={product.id} product={product} variables={variables} />
          </>
        )}
      </Panel>
    </>
  );
}

export function ProductsPage() {
  return (
    <InsurancePage
      title="Actuarial pricing" intro="Learn from past motor insurance contracts, then build a product and see what it earns."
      about={[
        { title: "Input", text: "Past contracts and their claims, and the variables that you allow in the price." },
        { title: "Output", text: "How often claims happen and what they cost, by type of driver, then the margin of a product." },
        { title: "Evaluation", text: "Claims expected and observed, on contracts that the model did not see." },
        { title: "Limits", text: "One country, one guarantee and past years. Very large claims are rare and hard to price." },
      ]}
    >
      {(overview) => <Content overview={overview} />}
    </InsurancePage>
  );
}
