import { useState } from "react";
import { FormMessage, text } from "../../lib/forms";
import { Loading, Page, Panel } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { useParameters, useUpdateParameter, type Parameter } from "./api";

const GROUPS = [
  { prefix: "trading.", title: "Trading" },
  { prefix: "market.", title: "Market" },
  { prefix: "risk.", title: "Risk limits" },
  { prefix: "stress.", title: "Bank stress testing" },
];

/** Amounts and counts are plain numbers. All other values are rates or shares. */
const isCount = (key: string) => key.startsWith("market.");
const isPlain = (key: string) => key.endsWith("initial_cash") || isCount(key);

function unit(key: string): string {
  if (isCount(key)) return "";
  return isPlain(key) ? " (USD)" : " (%)";
}

/** Rates and shares are stored as fractions: 0.0010 is shown as 0.1%. */
export function formatValue({ key, value }: Parameter): string {
  const number = Number(value);
  if (isCount(key)) return number.toLocaleString("en-US");
  if (isPlain(key)) return number.toLocaleString("en-US", { style: "currency", currency: "USD" });
  return number.toLocaleString("en-US", { style: "percent", maximumFractionDigits: 6 });
}

/** The value as typed in the form, in percent for rates and shares. */
function toInput({ key, value }: Parameter): string {
  return isPlain(key) ? value : String(Number((Number(value) * 100).toFixed(6)));
}

function toStored(key: string, input: string): string {
  return isPlain(key) ? input : String(Number((Number(input) / 100).toFixed(8)));
}

function ParameterRow({ parameter, editable }: { parameter: Parameter; editable: boolean }) {
  const [editing, setEditing] = useState(false);
  const update = useUpdateParameter();
  const { key, description } = parameter;

  if (!editing) {
    return (
      <tr>
        <td>{description}</td>
        <td className="number">{formatValue(parameter)}</td>
        {editable && (
          <td className="number">
            <button type="button" className="secondary" aria-label={`Edit: ${description}`} onClick={() => setEditing(true)}>
              Edit
            </button>
          </td>
        )}
      </tr>
    );
  }
  return (
    <tr>
      <td colSpan={3}>
        <form
          className="inline"
          onSubmit={(event) => {
            event.preventDefault();
            const value = toStored(key, text(new FormData(event.currentTarget), "value"));
            update.mutate({ key, value }, { onSuccess: () => setEditing(false) });
          }}
        >
          <label className="field">
            <span>{description}{unit(key)}</span>
            <input name="value" type="number" step="any" min="0" required autoFocus defaultValue={toInput(parameter)} />
          </label>
          <button type="submit" disabled={update.isPending}>Save</button>
          <button type="button" className="secondary" onClick={() => setEditing(false)}>Cancel</button>
          <FormMessage error={update.error} />
        </form>
      </td>
    </tr>
  );
}

export function ParametersPage() {
  const { can } = useAuth();
  const { data, error, isPending } = useParameters();
  const editable = can("parameters.manage");

  if (isPending) return <Loading label="Loading parameters…" />;
  if (error) return <FormMessage error={error} />;

  return (
    <Page title="Costs and limits of the simulation" description="Values used by the trading, risk and stress testing calculations. Each change is recorded in the audit log.">
      {GROUPS.map(({ prefix, title }) => (
        <Panel key={prefix} title={title}>
          <div className="scroll"><table>
            <thead>
              <tr>
                <th scope="col">Parameter</th>
                <th scope="col" className="number">Value</th>
                {editable && <th scope="col" className="number">Action</th>}
              </tr>
            </thead>
            <tbody>
              {data
                .filter((parameter) => parameter.key.startsWith(prefix))
                .map((parameter) => (
                  <ParameterRow key={parameter.key} parameter={parameter} editable={editable} />
                ))}
            </tbody>
          </table></div>
        </Panel>
      ))}
    </Page>
  );
}
