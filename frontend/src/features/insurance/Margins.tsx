import { useState } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { euros, useMargins, whole, type Product, type Variable, type VariableName } from "./api";

function Amount({ value }: { value: number }) {
  return <td className={`number ${value < 0 ? "down" : ""}`}>{euros(value)}</td>;
}

export function Margins({ product, variables }: { product: Product; variables: Variable[] }) {
  const [variable, setVariable] = useState<VariableName>("driver_age");
  const { data, error, isPending } = useMargins(product.id, variable);
  const total = (data ?? []).reduce(
    (sum, row) => ({
      label: "Total",
      years: sum.years + row.years,
      premiums: sum.premiums + row.premiums,
      flat_premiums: sum.flat_premiums + row.flat_premiums,
      expected_claims: sum.expected_claims + row.expected_claims,
      observed_claims: sum.observed_claims + row.observed_claims,
    }),
    { label: "Total", years: 0, premiums: 0, flat_premiums: 0, expected_claims: 0, observed_claims: 0 },
  );
  return (
    <>
      <h3>Margin of “{product.name}”</h3>
      <p className="muted">
        The premiums of this product, applied to contracts that the model did not see. Margin = premiums − claims, before the
        insurer’s expenses. The deductible and the limit are left out here.
      </p>
      <div className="row">
        <label className="field">
          <span>Show by</span>
          <select value={variable} onChange={(event) => setVariable(event.target.value as VariableName)}>
            {variables.map(({ name, label }) => <option key={name} value={name}>{label}</option>)}
          </select>
        </label>
      </div>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && (
        <div className="scroll spaced">
          <table className="dense">
            <thead>
              <tr>
                <th scope="col">Class</th>
                <th scope="col" className="number">Years insured</th>
                <th scope="col" className="number">Premiums</th>
                <th scope="col" className="number">Expected claims</th>
                <th scope="col" className="number">Expected margin</th>
                <th scope="col" className="number">Claims that happened</th>
                <th scope="col" className="number">Margin obtained</th>
                <th scope="col" className="number">Margin with one price for all</th>
              </tr>
            </thead>
            <tbody>
              {[...data, total].map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row === total ? <strong>Total</strong> : row.label}</th>
                  <td className="number">{whole(row.years)}</td>
                  <Amount value={row.premiums} />
                  <Amount value={row.expected_claims} />
                  <Amount value={row.premiums - row.expected_claims} />
                  <Amount value={row.observed_claims} />
                  <Amount value={row.premiums - row.observed_claims} />
                  <Amount value={row.flat_premiums - row.observed_claims} />
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted">
        A single very large claim can turn the result of a small class. With one price for everyone, the total is the same, but safe drivers pay for the risky ones. In a real market, safe
        drivers would leave for a cheaper insurer.
      </p>
    </>
  );
}
