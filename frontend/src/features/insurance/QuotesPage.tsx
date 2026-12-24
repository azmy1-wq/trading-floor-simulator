import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { Empty, Panel } from "../../lib/ui";
import { formatDate } from "../market/format";
import { percent } from "../portfolio/format";
import { euros, useCommand, type Overview, type Profile, type Quote, type VariableName } from "./api";
import { report } from "../guide/signals";
import { DataNote, InsurancePage } from "./Common";
import { SimulationPanel } from "./SimulationPanel";

const NUMBERS: Partial<Record<VariableName, { min: number; max: number; usual: number; hint?: string }>> = {
  driver_age: { min: 18, max: 100, usual: 35 },
  bonus_malus: { min: 50, max: 350, usual: 60, hint: "50: best driver. 100: new driver. More: past accidents" },
  vehicle_age: { min: 0, max: 100, usual: 5, hint: "Years" },
  vehicle_power: { min: 4, max: 15, usual: 6, hint: "From 4 to 15" },
};

function NewQuote({ overview, onDone }: { overview: Overview; onDone: (quote: Quote) => void }) {
  const create = useCommand<Quote>(onDone);
  const [chosen, setChosen] = useState(overview.products[0]?.id);
  const product = overview.products.find(({ id }) => id === chosen) ?? overview.products[0];
  const model = overview.models.find(({ id }) => id === product?.model_id);
  const used = model?.tariff.frequency_factors ?? {};
  if (!product) return <Empty title="No product yet" action={<Link className="button secondary" to="/insurance">Create a product</Link>}>A premium needs a product and its pricing model.</Empty>;
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const profile = Object.fromEntries(
          overview.variables.map(({ name, is_choice }) => [name, is_choice ? text(form, name) : Number(text(form, name))]),
        ) as Profile;
        create.mutate({ path: "quotes", body: { product_id: product.id, profile } });
      }}
    >
      <div className="cards choices">
        <label className="field">
          <span>Product</span>
          <select value={product.id} onChange={(event) => setChosen(Number(event.target.value))}>
            {overview.products.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        {overview.variables.map(({ name, label, classes, is_choice }) => {
          const ignored = name in used ? undefined : "Not used by the model of this product";
          const limits = NUMBERS[name];
          return is_choice ? (
            <label className="field" key={name}>
              <span>{label}</span>
              <select name={name}>{classes.map((item) => <option key={item}>{item}</option>)}</select>
              {ignored && <small className="muted">{ignored}</small>}
            </label>
          ) : (
            <Field
              key={name} label={label} name={name} type="number" required min={limits?.min} max={limits?.max}
              defaultValue={limits?.usual} hint={ignored ?? limits?.hint}
            />
          );
        })}
      </div>
      {model?.is_synthetic && !overview.data?.is_synthetic && (
        <p className="notice">
          The model of this product learned from invented contracts. Real ones have arrived since: train a new model and give it to
          the product.
        </p>
      )}
      <FormMessage error={create.error} />
      <button type="submit" data-guide="quote-run" disabled={create.isPending}>Calculate the premium</button>
    </form>
  );
}

/** Red makes the driver dearer, blue cheaper. The bar compares the sizes of the factors, up and down. */
function Factor({ factor, largest }: { factor: number; largest: number }) {
  const change = factor - 1;
  const size = largest > 0 ? (Math.abs(Math.log(factor)) / largest) * 50 : 0;
  const isNone = Math.abs(change) < 0.0005;
  return (
    <>
      <span className="balance" aria-hidden="true">
        <span className={change > 0 ? "falling" : "rising"} style={{ width: `${size}%`, left: `${change > 0 ? 50 : 50 - size}%` }} />
      </span>
      <span className={`nowrap ${isNone ? "" : change > 0 ? "down" : "up"}`}>
        {!isNone && (change > 0 ? "▲ " : "▼ ")}×{factor.toFixed(2)}
      </span>
    </>
  );
}

function Details({ quote }: { quote: Quote }) {
  const { price, factors } = quote;
  const largest = Math.max(...factors.map(({ factor }) => Math.abs(Math.log(factor))));
  return (
    <>
      <Panel title={`“${quote.product}”: ${euros(price.premium, 2)}`} guide="quote-result">
        <p>
          This driver has <strong>{percent(price.claim_probability)}</strong> risk of at least one claim during the contract, and{" "}
          {percent(price.payment_probability)} of a claim that the insurer must pay. An average claim costs{" "}
          {euros(price.average_claim)}, of which the insurer pays {euros(price.average_payment)}.
        </p>
        <div className="cards panels">
          <div>
            <h3>From the average driver to this one</h3>
            <div className="scroll">
              <table>
                <tbody>
                  <tr><th scope="row">Average driver, cost per year</th><td><strong>{euros(quote.average_cost, 2)}</strong></td></tr>
                  {factors.map(({ name, label, factor }) => (
                    <tr key={name}>
                      <th scope="row">{label}: {quote.profile[name]}</th>
                      <td className="effect"><Factor factor={factor} largest={largest} /></td>
                    </tr>
                  ))}
                  <tr>
                    <th scope="row">This driver, cost per year</th>
                    <td><strong>{euros(price.yearly_frequency * price.average_claim, 2)}</strong></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          <div>
            <h3>From the cost to the premium</h3>
            <div className="scroll">
              <table>
                <tbody>
                  <tr><th scope="row">Expected claims, after the terms of the contract</th><td className="number">{euros(price.expected_claims, 2)}</td></tr>
                  <tr><th scope="row">+ Safety loading</th><td className="number">{euros(price.safety, 2)}</td></tr>
                  <tr><th scope="row">+ Expenses</th><td className="number">{euros(price.expenses, 2)}</td></tr>
                  <tr><th scope="row">+ Profit</th><td className="number">{euros(price.profit, 2)}</td></tr>
                  <tr><th scope="row">= Premium</th><td className="number"><strong>{euros(price.premium, 2)}</strong></td></tr>
                  <tr><th scope="row">Margin (premium − expected claims)</th><td className="number">{euros(price.premium - price.expected_claims, 2)}</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </Panel>
      <div className="panel"><SimulationPanel key={quote.id} quote={quote} /></div>
    </>
  );
}

function Content({ overview }: { overview: Overview }) {
  const [opened, setOpened] = useState<number>();
  const quote = overview.quotes.find(({ id }) => id === opened) ?? overview.quotes[0];
  return (
    <>
      <DataNote data={overview.data} />
      <p className="notice">A student exercise. Describe an invented driver: no name is asked, and this is not a real offer.</p>
      <Panel title="Describe a driver"><NewQuote overview={overview} onDone={({ id }) => {
        setOpened(id);
        report("quote");
      }} /></Panel>
      {quote && (
        <>
          <Details quote={quote} />
          <Panel title="Last premiums calculated">
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Product</th>
                    <th scope="col">Driver</th>
                    <th scope="col" className="number">Risk of a claim</th>
                    <th scope="col" className="number">Premium</th>
                    <th scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {overview.quotes.map(({ id, product, created_at, profile, price }) => (
                    <tr key={id}>
                      <th scope="row">{product}<br /><small className="muted">{formatDate(created_at)}</small></th>
                      <td>
                        Age {profile.driver_age}, bonus-malus {profile.bonus_malus}, vehicle of {profile.vehicle_age} years, power{" "}
                        {profile.vehicle_power}, {profile.fuel}, area {profile.area}
                      </td>
                      <td className="number">{percent(price.claim_probability)}</td>
                      <td className="number">{euros(price.premium, 2)}</td>
                      <td>
                        <button type="button" className="secondary" aria-pressed={id === quote.id} aria-label={`Open the quote of ${euros(price.premium, 2)}`} onClick={() => setOpened(id)}>
                          Open
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </>
  );
}

export function QuotesPage() {
  return (
    <InsurancePage
      title="Policies and premiums" intro="Describe a driver and see the risk, the premium and the reasons behind it."
      about={[
        { title: "Input", text: "A product, with its deductible and its limit, and the profile of an invented driver." },
        { title: "Output", text: "The risk of a claim, the premium, and the result of the insurer over thousands of simulated years." },
        { title: "Evaluation", text: "Each variable shows how much it raises or lowers the price, compared with the average driver." },
        { title: "Limits", text: "Not a real offer. The simulation supposes that drivers have accidents independently." },
      ]}
    >
      {(overview) => <Content overview={overview} />}
    </InsurancePage>
  );
}
