import { useParameters, type Parameter } from "./api";

const GROUPS = [
  { prefix: "trading.", title: "Trading" },
  { prefix: "risk.", title: "Risk limits" },
  { prefix: "stress.", title: "Bank stress testing" },
];

/** Rates and shares are stored as fractions: 0.0010 is shown as 0.1%. */
export function formatValue({ key, value }: Parameter): string {
  const number = Number(value);
  if (key === "trading.initial_cash") {
    return number.toLocaleString("en-US", { style: "currency", currency: "USD" });
  }
  return number.toLocaleString("en-US", { style: "percent", maximumFractionDigits: 3 });
}

export function ParametersPage() {
  const { data, error, isPending } = useParameters();

  if (isPending) return <p role="status">Loading parameters…</p>;
  if (error) return <p role="alert">{error.message}</p>;

  return (
    <section>
      <h1>Simulation parameters</h1>
      <p className="muted">Default values used by the trading, risk and stress testing calculations.</p>
      {GROUPS.map(({ prefix, title }) => (
        <div key={prefix}>
          <h2>{title}</h2>
          <table>
            <thead>
              <tr>
                <th scope="col">Parameter</th>
                <th scope="col" className="number">Value</th>
              </tr>
            </thead>
            <tbody>
              {data
                .filter((parameter) => parameter.key.startsWith(prefix))
                .map((parameter) => (
                  <tr key={parameter.key}>
                    <td>{parameter.description}</td>
                    <td className="number">{formatValue(parameter)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      ))}
    </section>
  );
}
