import { percent } from "../portfolio/format";
import { INDICATORS, type Run } from "./api";

const WIDTH = 640;
const HEIGHT = 240;
const LEFT = 48;
const RIGHT = 150;
const TOP = 16;
const BOTTOM = 30;
const YEARS = ["Today", "Year 1", "Year 2", "Year 3"];

/** Three years of one indicator, without and with the shocks. */
export function PathChart({ run, indicator, minimum }: { run: Run; indicator: string; minimum?: number }) {
  const lines = [
    { key: "without", label: "Without shocks", values: run.baseline.map((year) => year[indicator] ?? 0) },
    { key: "with", label: "With shocks", values: run.stressed.map((year) => year[indicator] ?? 0) },
  ];
  const all = [...lines.flatMap(({ values }) => values), ...(minimum === undefined ? [] : [minimum])];
  const [lowest, highest] = [Math.min(...all), Math.max(...all)];
  const margin = (highest - lowest || Math.abs(highest) || 0.01) * 0.12;
  const [low, high] = [lowest - margin, highest + margin];
  const x = (year: number) => LEFT + (year * (WIDTH - LEFT - RIGHT)) / 3;
  const y = (value: number) => TOP + ((high - value) * (HEIGHT - TOP - BOTTOM)) / (high - low);
  const ticks = [0, 1, 2, 3].map((step) => low + margin / 2 + (step * (high - low - margin)) / 3);

  // Names at the end of the lines, kept apart when the lines meet.
  const names = [
    ...lines.map(({ key, label, values }) => ({ key, label, at: y(values.at(-1) ?? 0) })),
    ...(minimum === undefined ? [] : [{ key: "minimum", label: "Minimum", at: y(minimum) }]),
  ].toSorted((a, b) => a.at - b.at);
  names.forEach((name, index) => {
    const above = names[index - 1];
    if (above) name.at = Math.max(name.at, above.at + 18);
  });
  const overflow = (names.at(-1)?.at ?? 0) - (HEIGHT - 8);
  return (
    <svg
      className="path" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img"
      aria-label={`${INDICATORS[indicator]?.label}: ${lines
        .map(({ label, values }) => `${label.toLowerCase()} ${values.map((value) => percent(value)).join(", ")}`)
        .join("; ")}`}
    >
      {ticks.map((tick) => (
        <g key={tick}>
          <line className="path-grid" x1={LEFT} x2={WIDTH - RIGHT} y1={y(tick)} y2={y(tick)} />
          <text x={LEFT - 8} y={y(tick) + 4} textAnchor="end">{percent(tick)}</text>
        </g>
      ))}
      {YEARS.map((year, index) => (
        <text key={year} x={x(index)} y={HEIGHT - 8} textAnchor="middle">{year}</text>
      ))}
      {minimum !== undefined && (
        <line className="path-minimum" x1={LEFT} x2={WIDTH - RIGHT} y1={y(minimum)} y2={y(minimum)} />
      )}
      {lines.map(({ key, label, values }) => (
        <g key={key} className={`path-${key}`}>
          <polyline points={values.map((value, year) => `${x(year)},${y(value)}`).join(" ")} />
          {values.map((value, year) => (
            <g key={YEARS[year]}>
              <circle cx={x(year)} cy={y(value)} r={4} />
              <circle className="path-target" cx={x(year)} cy={y(value)} r={14}>
                <title>{`${YEARS[year]}, ${label.toLowerCase()}: ${percent(value)}`}</title>
              </circle>
            </g>
          ))}
        </g>
      ))}
      {names.map(({ key, label, at }) => (
        <g key={key}>
          <line className={`path-key path-key-${key}`} x1={WIDTH - RIGHT + 12} x2={WIDTH - RIGHT + 28} y1={at - Math.max(0, overflow)} y2={at - Math.max(0, overflow)} />
          <text x={WIDTH - RIGHT + 34} y={at + 4 - Math.max(0, overflow)}>{label}</text>
        </g>
      ))}
    </svg>
  );
}
