import { useState } from "react";
import { Field, FormMessage, text } from "../../lib/forms";
import { ConfirmButton, Loading, Panel } from "../../lib/ui";
import { useCommand, useTriangle, whole, type Overview, type Triangle } from "./api";
import { InsurancePage } from "./Common";

function TriangleTable({ triangle }: { triangle: Triangle }) {
  const { amounts, first_year, reserve } = triangle;
  return (
    <div className="scroll">
      <table className="dense">
        <caption className="muted">Total paid, by year of accident. Shaded amounts are estimated.</caption>
        <thead>
          <tr>
            <th scope="col">Accidents of year</th>
            {amounts.map((_, delay) => (
              <th scope="col" className="number" key={`delay-${delay}`}>{delay === 0 ? "Same year" : `+${delay}`}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {reserve.completed.map((row, year) => (
            <tr key={first_year + year}>
              <th scope="row">{first_year + year}</th>
              {row.map((value, delay) => {
                const isEstimated = delay >= (amounts[year]?.length ?? 0);
                return (
                  <td className={`number ${isEstimated ? "estimated" : ""}`} key={`${year}-${delay}`}>
                    {whole(value)}{isEstimated && <span className="hidden"> (estimated)</span>}
                  </td>
                );
              })}
            </tr>
          ))}
          <tr>
            <th scope="row">Growth to the next year</th>
            {reserve.factors.map((factor, delay) => (
              <td className="number" key={`factor-${delay}`}>×{factor.toFixed(3)}</td>
            ))}
            <td />
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function Opened({ id }: { id: number }) {
  const { data, error, isPending } = useTriangle(id);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  const { reserve } = data;
  return (
    <Panel title={`${data.name}: ${whole(reserve.total)} to keep`}>
      <p>
        {whole(reserve.paid.reduce((sum, value) => sum + value, 0))} is already paid for these accidents, and{" "}
        <strong>{whole(reserve.total)}</strong> should still be paid.{" "}
        {reserve.error === null
          ? "The triangle is too small to give a margin of error."
          : `The usual error of this estimate is ${whole(reserve.error)}${
              reserve.total > 0 ? `, or ${((reserve.error / reserve.total) * 100).toFixed(0)}% of it` : ""
            } (method of Mack).`}
      </p>
      <p className="muted">Source: {data.source}.</p>
      <TriangleTable triangle={data} />
      <h3>Reserve of each year</h3>
      <div className="scroll">
        <table className="dense">
          <thead>
            <tr>
              <th scope="col">Accidents of year</th>
              <th scope="col" className="number">Already paid</th>
              <th scope="col" className="number">Final cost expected</th>
              <th scope="col" className="number">Reserve</th>
            </tr>
          </thead>
          <tbody>
            {reserve.reserves.map((value, year) => (
              <tr key={data.first_year + year}>
                <th scope="row">{data.first_year + year}</th>
                <td className="number">{whole(reserve.paid[year] ?? 0)}</td>
                <td className="number">{whole(reserve.final[year] ?? 0)}</td>
                <td className="number">{whole(value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        The Chain Ladder method supposes that payments of recent years will grow as those of past years did. A change in the law,
        in prices or in the way claims are handled makes it wrong.
      </p>
    </Panel>
  );
}

const EXAMPLE = "1000 1500 1650 1700\n1100 1700 1850\n1200 1750\n1300";

/** One line per year. Spaces, tabs or semicolons separate the amounts, as in a copy from Excel. */
export function readAmounts(written: string): number[][] {
  return written.trim().split(/\n/).map((line) =>
    line.trim().split(/[\s;]+/).filter((item) => item !== "").map((item) => Number(item.replace(",", "."))),
  );
}

function NewTriangle({ onDone }: { onDone: (triangle: Triangle) => void }) {
  const create = useCommand<Triangle>(onDone);
  const [problem, setProblem] = useState<Error | null>(null);
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const amounts = readAmounts(text(form, "amounts"));
        const isWrong = amounts.flat().some((value) => !Number.isFinite(value));
        setProblem(isWrong ? new Error("Write only numbers, without a separator for thousands.") : null);
        if (!isWrong) {
          create.mutate({ path: "triangles", body: { name: text(form, "name"), first_year: Number(text(form, "first_year")), amounts } });
        }
      }}
    >
      <div className="row">
        <Field label="Name" name="name" required maxLength={100} />
        <Field label="First year of accident" name="first_year" type="number" required min={1900} max={2100} defaultValue={2022} />
      </div>
      <label className="field">
        <span>Total paid so far</span>
        <textarea name="amounts" rows={6} required defaultValue={EXAMPLE} />
        <small className="muted">
          One line per year of accident, the oldest first. On each line, the total paid after one year, two years, and so on. Each
          line has one amount fewer. You can paste cells from Excel.
        </small>
      </label>
      <FormMessage error={problem ?? create.error} />
      <button type="submit" disabled={create.isPending}>Calculate the reserve</button>
    </form>
  );
}

function Content({ overview }: { overview: Overview }) {
  const [opened, setOpened] = useState<number>();
  const remove = useCommand();
  const chosen = overview.triangles.find(({ id }) => id === opened) ?? overview.triangles[0];
  return (
    <>
      <div className="row spaced-below">
        <label className="field">
          <span>Triangle</span>
          <select value={chosen?.id} onChange={(event) => setOpened(Number(event.target.value))}>
            {overview.triangles.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        {chosen && !chosen.is_public && (
          <ConfirmButton
            label="Delete" name="Delete this triangle" question={`Delete “${chosen.name}”?`} disabled={remove.isPending}
            onConfirm={() => remove.mutate({ method: "DELETE", path: `triangles/${chosen.id}` })}
          >
            Its amounts and its reserve are lost.
          </ConfirmButton>
        )}
      </div>
      <FormMessage error={remove.error} />
      {chosen && <Opened id={chosen.id} />}
      <Panel title="Your own triangle"><NewTriangle onDone={({ id }) => setOpened(id)} /></Panel>
    </>
  );
}

export function ReservesPage() {
  return (
    <InsurancePage
      title="Claims and reserves" intro="Some accidents are paid over many years. How much must the insurer keep for those that already happened?"
      about={[
        { title: "Input", text: "A triangle: the total paid for the accidents of each year, one year later, two years later, and so on." },
        { title: "Output", text: "What is still to pay for each year of accident. This is the reserve." },
        { title: "Evaluation", text: "The usual error of the estimate, by the method of Mack." },
        { title: "Limits", text: "Chain Ladder supposes that recent accidents will be paid at the same pace as older ones." },
      ]}
    >
      {(overview) => <Content overview={overview} />}
    </InsurancePage>
  );
}
