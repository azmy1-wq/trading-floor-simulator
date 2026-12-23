import { useState } from "react";
import { Empty, Segments } from "../../lib/ui";
import { CLASSES } from "../market/format";
import type { Portfolio } from "./api";
import { money, percent } from "./format";

// The colour follows the kind of asset, in every portfolio.
const COLOURS: Record<string, string> = {
  stock: "var(--series-1)", bond: "var(--series-2)", commodity: "var(--series-3)", currency: "var(--series-4)", cash: "var(--series-5)",
};

type By = "class" | "asset";

/** How the value is spread, cash included. */
export function Allocation({ portfolio }: { portfolio: Portfolio }) {
  const [by, setBy] = useState<By>("class");
  const cash = { name: "Cash", kind: "cash", value: portfolio.cash };
  const assets = portfolio.open_positions
    .map(({ symbol, asset_class: kind, value }) => ({ name: symbol, kind: kind as string, value }))
    .toSorted((a, b) => b.value - a.value);
  const classes = CLASSES.map(({ id, title }) => ({
    name: title, kind: id as string, value: assets.filter(({ kind }) => kind === id).reduce((sum, { value }) => sum + value, 0),
  })).filter(({ value }) => value > 0);
  const parts = [...(by === "class" ? classes : assets), cash].filter(({ value }) => value > 0);
  if (parts.length === 0 || portfolio.total_value <= 0) return <Empty title="Nothing to divide">This portfolio is empty.</Empty>;
  return (
    <>
      <Segments label="Divide by" value={by} onChange={setBy} options={[{ id: "class", label: "By class" }, { id: "asset", label: "By asset" }]} />
      <div className="split spaced" aria-hidden="true">
        {parts.map(({ name, kind, value }) => (
          <span key={name} title={`${name}: ${percent(value / portfolio.total_value)}`} style={{ flexGrow: value, background: COLOURS[kind] }} />
        ))}
      </div>
      <table>
        <tbody>
          {parts.map(({ name, kind, value }) => (
            <tr key={name}>
              <th scope="row"><span className="swatch" style={{ background: COLOURS[kind] }} />{name}</th>
              <td className="number">{money(value)}</td>
              <td className="number">{percent(value / portfolio.total_value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
