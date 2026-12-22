import { useState } from "react";
import { Field, FormMessage, text } from "../../lib/forms";
import { percent } from "../portfolio/format";
import { euros, useSimulation, whole, type Quote, type Simulation } from "./api";

const WIDTH = 640;
const HEIGHT = 220;
const LEFT = 8;
const TOP = 12;
const BOTTOM = 30;

/** How many simulated years ended with each result. Losses are red, on the left of zero. */
function Results({ simulation }: { simulation: Simulation }) {
  const { edges, counts, years } = simulation;
  const [low, high] = [edges[0] ?? 0, edges.at(-1) ?? 1];
  const x = (value: number) => LEFT + ((value - low) * (WIDTH - 2 * LEFT)) / (high - low);
  const highest = Math.max(...counts);
  const base = HEIGHT - BOTTOM;
  const marks = low < 0 && high > 0 ? [low, 0, high] : [low, high];
  return (
    <svg
      className="path" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img"
      aria-label={`Results of ${whole(years)} simulated years, from ${euros(low)} to ${euros(high)}. ${percent(simulation.loss_probability)} are losses.`}
    >
      {counts.map((count, index) => {
        const [start, end] = [edges[index] ?? 0, edges[index + 1] ?? 0];
        const size = (count / highest) * (base - TOP);
        return (
          <rect
            key={start} className={(start + end) / 2 < 0 ? "histogram-loss" : "histogram-gain"}
            x={x(start) + 1} width={Math.max(1, x(end) - x(start) - 2)} y={base - size} height={size} rx={2}
          >
            <title>{`${euros(start)} to ${euros(end)}: ${percent(count / years)} of the years`}</title>
          </rect>
        );
      })}
      <line className="path-grid" x1={LEFT} x2={WIDTH - LEFT} y1={base} y2={base} />
      {marks.map((mark) => {
        const isNear = mark !== 0 || (x(0) - x(low) > 90 && x(high) - x(0) > 90);
        return isNear && (
          <text key={mark} x={x(mark)} y={HEIGHT - 8} textAnchor={mark === low ? "start" : mark === high ? "end" : "middle"}>
            {euros(mark)}
          </text>
        );
      })}
      {low < 0 && high > 0 && <line className="histogram-zero" x1={x(0)} x2={x(0)} y1={TOP} y2={base} />}
    </svg>
  );
}

export function SimulationPanel({ quote }: { quote: Quote }) {
  const usual = Number(quote.price.premium.toFixed(2));
  const [asked, setAsked] = useState({ contracts: 10_000, premium: usual });
  const { data, error, isPending } = useSimulation(quote.id, asked.contracts, asked.premium);
  return (
    <>
      <h3>What can happen to the insurer</h3>
      <p className="muted">
        Imagine many drivers like this one. The computer plays the contract {whole(data?.years ?? 5000)} times, with claims drawn
        at random. Change the price or the number of contracts and compare.
      </p>
      <form
        className="row"
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          setAsked({ contracts: Number(text(form, "contracts")), premium: Number(text(form, "premium")) });
        }}
      >
        <Field label="Number of contracts" name="contracts" type="number" required min={1} max={100000} defaultValue={asked.contracts} />
        <Field label="Price charged (€)" name="premium" type="number" required min={0} max={1000000} step="any" defaultValue={usual} />
        <button type="submit">Simulate</button>
      </form>
      {isPending && <p role="status">Simulating…</p>}
      <FormMessage error={error} />
      {data && (
        <>
          <p>
            The insurer loses money in <strong>{percent(data.loss_probability)}</strong> of the cases. To survive the worst case
            in 200, it must hold <strong>{euros(data.capital)}</strong> beside the premiums.
          </p>
          <Results simulation={data} />
          <p className="legend">
            <span className="legend-item"><span className="key histogram-key-loss" /> Loss</span>
            <span className="legend-item"><span className="key key-blue" /> Gain</span>
            <span className="muted">The first bar also holds the few worse cases. Very large claims cause most of the losses: try a product with a limit per claim.</span>
          </p>
          <div className="scroll">
            <table>
              <tbody>
                <tr><th scope="row">Premiums</th><td className="number">{euros(data.premiums)}</td></tr>
                <tr><th scope="row">Expenses</th><td className="number">{euros(data.expenses)}</td></tr>
                <tr><th scope="row">Claims expected by the formula</th><td className="number">{euros(data.expected_claims)}</td></tr>
                <tr><th scope="row">Claims on average in the simulation</th><td className="number">{euros(data.average_claims)}</td></tr>
                <tr><th scope="row">Claims in the worst case in 200</th><td className="number">{euros(data.worst_claims)}</td></tr>
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
