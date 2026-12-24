import { useState } from "react";
import { percent } from "../portfolio/format";
import { VARIABLES, variableName, type AssetPrediction } from "./api";

const FIRST = 6;

function points(effect: number): string {
  const text = Math.abs(effect * 100).toFixed(1);
  if (text === "0.0") return "0.0 points";
  return `${effect > 0 ? "▲ +" : "▼ −"}${text} points`;
}

/** Bars go right when a variable raises the probability, left when it lowers it. */
function Effect({ effect, largest }: { effect: number; largest: number }) {
  const width = largest > 0 ? (Math.abs(effect) / largest) * 50 : 0;
  return (
    <>
      <span className="balance" aria-hidden="true">
        <span
          className={effect > 0 ? "rising" : "falling"}
          style={{ width: `${width}%`, left: `${effect > 0 ? 50 : 50 - width}%` }}
        />
      </span>
      <span className={effect > 0 ? "up" : "down"}>{points(effect)}</span>
    </>
  );
}

/** From the average answer of the model to this prediction, one variable at a time. */
export function Explanation({ prediction }: {
  prediction: Pick<AssetPrediction, "probability" | "base_probability" | "steps">;
}) {
  const [all, setAll] = useState(false);
  const { steps } = prediction;
  const shown = all ? steps : steps.slice(0, FIRST);
  const others = steps.slice(shown.length).reduce((total, step) => total + step.effect, 0);
  const largest = Math.max(...steps.map(({ effect }) => Math.abs(effect)));
  return (
    <>
      <div className="scroll" data-guide="explanation">
        <table>
          <thead>
            <tr>
              <th scope="col">Variable</th>
              <th scope="col" className="number">Value that day</th>
              <th scope="col">Effect on the probability</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Average answer of the model</th>
              <td />
              <td><strong>{percent(prediction.base_probability)}</strong></td>
            </tr>
            {shown.map(({ name, value, effect }) => (
              <tr key={name}>
                <th scope="row">{variableName(name)}</th>
                <td className="number">{VARIABLES[name]?.show(value) ?? value}</td>
                <td className="effect"><Effect effect={effect} largest={largest} /></td>
              </tr>
            ))}
            {!all && steps.length > FIRST && (
              <tr>
                <th scope="row">The {steps.length - FIRST} other variables</th>
                <td />
                <td className="effect"><Effect effect={others} largest={largest} /></td>
              </tr>
            )}
            <tr>
              <th scope="row">Prediction</th>
              <td />
              <td><strong>{percent(prediction.probability)}</strong></td>
            </tr>
          </tbody>
        </table>
      </div>
      {steps.length > FIRST && (
        <button type="button" className="secondary spaced" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? "Show the main variables" : `Show all ${steps.length} variables`}
        </button>
      )}
      <p className="muted">
        Method: SHAP. It explains how the model reached its answer. It does not prove that a variable makes the price move.
      </p>
    </>
  );
}
