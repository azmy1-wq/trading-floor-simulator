import { Key } from "../market/Chart";
import { formatDate } from "../market/format";
import type { Day } from "./api";

const [WIDTH, HEIGHT, LEFT, TOP, BOTTOM] = [720, 200, 36, 10, 26];
const SERIES = [
  { name: "orders", label: "Orders", tone: "blue" },
  { name: "simulations", label: "Simulations", tone: "orange" },
] as const;

export function DayChart({ days }: { days: Day[] }) {
  const highest = Math.max(4, ...days.flatMap((day) => [day.orders, day.simulations]));
  const step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find((size) => highest / size <= 4) ?? 5000;
  const top = Math.ceil(highest / step) * step;
  const slot = (WIDTH - LEFT) / days.length;
  const bar = (slot - 10) / 2;
  const y = (value: number) => TOP + (1 - value / top) * (HEIGHT - TOP - BOTTOM);
  return (
    <>
      <p className="legend">
        {SERIES.map(({ name, label, tone }) => <span key={name} className="legend-item"><Key tone={tone} /> {label}</span>)}
      </p>
      <svg className="path" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label="Orders and simulations of each day. The table below gives the figures.">
        {Array.from({ length: top / step + 1 }, (_, index) => index * step).map((tick) => (
          <g key={tick}>
            <line className="path-grid" x1={LEFT} x2={WIDTH} y1={y(tick)} y2={y(tick)} />
            <text x={LEFT - 8} y={y(tick) + 4} textAnchor="end">{tick}</text>
          </g>
        ))}
        {days.map((day, index) => {
          const left = LEFT + index * slot;
          return (
            <g key={day.day}>
              {SERIES.map(({ name, tone }, position) => day[name] > 0 && (
                <rect
                  key={name} className={`bar-${tone}`} rx={2}
                  x={left + 4 + position * (bar + 2)} width={bar} y={y(day[name])} height={y(0) - y(day[name])}
                />
              ))}
              {index % 2 === days.length % 2 && (
                <text x={left + slot / 2} y={HEIGHT - 8} textAnchor="middle">{formatDate(day.day).slice(0, -5)}</text>
              )}
              <rect className="path-target" x={left} width={slot} y={TOP} height={HEIGHT - TOP - BOTTOM}>
                <title>{`${formatDate(day.day)}: ${day.orders} orders, ${day.simulations} simulations`}</title>
              </rect>
            </g>
          );
        })}
      </svg>
      <details>
        <summary>Figures of each day</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Day (UTC)</th>
                {SERIES.map(({ name, label }) => <th key={name} scope="col" className="number">{label}</th>)}
              </tr>
            </thead>
            <tbody>
              {days.map((day) => (
                <tr key={day.day}>
                  <th scope="row">{formatDate(day.day)}</th>
                  <td className="number">{day.orders}</td>
                  <td className="number">{day.simulations}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}
