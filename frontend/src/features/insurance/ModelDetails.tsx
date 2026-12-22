import { percent } from "../portfolio/format";
import { euros, whole, type PricingModel, type Variable } from "./api";

export function ModelDetails({ model, variables }: { model: PricingModel; variables: Variable[] }) {
  const { metrics, tariff } = model;
  const highest = Math.max(...metrics.groups.flatMap(({ expected, observed }) => [expected, observed]));
  return (
    <>
      <h3>Is “{model.name}” right?</h3>
      <p>
        On {whole(metrics.contracts)} contracts that it did not see, the model expects {whole(metrics.expected_claims)} claims,
        and {whole(metrics.observed_claims)} happened. It expects a cost of {euros(metrics.expected_cost)}, and{" "}
        {euros(metrics.observed_cost)} was paid: a few very large claims are enough to move this total. Its variables explain{" "}
        {percent(metrics.explained)} of the differences between groups of similar drivers. The rest comes from chance and from what the model does not know.
      </p>
      <div className="scroll">
        <table>
          <caption className="muted">Claims per 100 years insured, from the drivers the model finds safest to the riskiest</caption>
          <thead>
            <tr>
              <th scope="col">Fifth of the contracts</th>
              <th scope="col">Expected</th>
              <th scope="col">Observed</th>
            </tr>
          </thead>
          <tbody>
            {metrics.groups.map((group, index) => (
              <tr key={group.expected}>
                <th scope="row">{index === 0 ? "1, safest" : index === metrics.groups.length - 1 ? `${index + 1}, riskiest` : index + 1}</th>
                {[group.expected, group.observed].map((value, column) => (
                  <td className="effect" key={column === 0 ? "expected" : "observed"}>
                    <span className="bar" aria-hidden="true"><span style={{ width: `${(value / highest) * 100}%` }} /></span>
                    {(value * 100).toFixed(1)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details>
        <summary>Factors of the model</summary>
        <p className="muted">
          Reference driver: {(tariff.base_frequency * 100).toFixed(1)} claims per 100 years, {euros(tariff.base_severity)} per
          claim. Each class multiplies these figures. ×1.00 marks the most common class.
        </p>
        <div className="scroll">
          <table className="dense">
            <thead>
              <tr>
                <th scope="col">Class</th>
                <th scope="col" className="number">Number of claims</th>
                <th scope="col" className="number">Cost of a claim</th>
              </tr>
            </thead>
            {variables.filter(({ name }) => tariff.frequency_factors[name]).map(({ name, label, classes }) => (
              <tbody key={name}>
                <tr><th scope="rowgroup" colSpan={3}><strong>{label}</strong></th></tr>
                {classes.map((title, index) => (
                  <tr key={title}>
                    <th scope="row">{title}</th>
                    <td className="number">×{tariff.frequency_factors[name]?.[index]?.toFixed(2)}</td>
                    <td className="number">×{tariff.severity_factors[name]?.[index]?.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            ))}
          </table>
        </div>
      </details>
    </>
  );
}
