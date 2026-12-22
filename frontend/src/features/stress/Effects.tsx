import { points } from "./api";

/** The bar goes right for a rise and left for a fall. Red is bad for the bank, blue is good. */
export function Effect({ value, largest, isRiseGood }: { value: number; largest: number; isRiseGood: boolean }) {
  const width = largest > 0 ? (Math.abs(value) / largest) * 50 : 0;
  const isGood = value > 0 === isRiseGood;
  const isNone = points(value) === "0.0 points";
  return (
    <>
      <span className="balance" aria-hidden="true">
        <span
          className={isGood ? "rising" : "falling"}
          style={{ width: `${width}%`, left: `${value > 0 ? 50 : 50 - width}%` }}
        />
      </span>
      <span className={isNone ? undefined : isGood ? "up" : "down"}>{points(value)}</span>
    </>
  );
}

interface Row {
  key: string;
  label: string;
  value: number;
}

/** A starting figure, the effects that change it, and the figure at the end. */
export function Effects({ title, start, end, rows, isRiseGood }: {
  title: string;
  start: { label: string; value: string };
  end: { label: string; value: string };
  rows: Row[];
  isRiseGood: boolean;
}) {
  const largest = Math.max(...rows.map(({ value }) => Math.abs(value)));
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">{title}</th>
            <th scope="col">Effect</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">{start.label}</th>
            <td><strong>{start.value}</strong></td>
          </tr>
          {rows.toSorted((a, b) => Math.abs(b.value) - Math.abs(a.value)).map(({ key, label, value }) => (
            <tr key={key}>
              <th scope="row">{label}</th>
              <td className="effect"><Effect value={value} largest={largest} isRiseGood={isRiseGood} /></td>
            </tr>
          ))}
          <tr>
            <th scope="row">{end.label}</th>
            <td><strong>{end.value}</strong></td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}
