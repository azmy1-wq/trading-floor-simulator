import { Key } from "../market/Chart";

const [WIDTH, HEIGHT, LEFT, RIGHT, TOP, BOTTOM] = [640, 260, 44, 12, 12, 28];

export interface WeekLine {
  label: string;
  tone: "blue" | "orange" | "aqua" | "grey";
  /** Starts at 100. */
  values: number[];
}

/** Everything starts at 100, so that different things can share one scale. */
export function WeekChart({ lines, weeks }: { lines: WeekLine[]; weeks: number }) {
  const all = lines.flatMap(({ values }) => values);
  const [low, high] = [Math.min(...all, 98) - 1, Math.max(...all, 102) + 1];
  const x = (week: number) => LEFT + (week * (WIDTH - LEFT - RIGHT)) / weeks;
  const y = (value: number) => TOP + ((high - value) * (HEIGHT - TOP - BOTTOM)) / (high - low);
  const step = [1, 2, 5, 10, 20, 50].find((size) => (high - low) / size <= 6) ?? 100;
  const ticks: number[] = [];
  for (let tick = Math.ceil(low / step) * step; tick <= high; tick += step) ticks.push(tick);
  return (
    <>
      <p className="legend">
        {lines.map(({ label, tone, values }) => (
          <span key={label} className="legend-item"><Key tone={tone} /> {label} {(values.at(-1) ?? 100).toFixed(1)}</span>
        ))}
      </p>
      <svg
        className="path" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img"
        aria-label={`From 100 at the start: ${lines.map(({ label, values }) => `${label} ${values.map((value) => value.toFixed(1)).join(", ")}`).join("; ")}`}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="path-grid" x1={LEFT} x2={WIDTH - RIGHT} y1={y(tick)} y2={y(tick)} />
            <text x={LEFT - 8} y={y(tick) + 4} textAnchor="end">{tick}</text>
          </g>
        ))}
        {Array.from({ length: weeks + 1 }, (_, week) => (
          <text key={week} x={x(week)} y={HEIGHT - 8} textAnchor={week === weeks ? "end" : "middle"}>{week === 0 ? "Start" : week}</text>
        ))}
        {lines.map(({ label, tone, values }) => (
          <g key={label} className={`line-${tone}`}>
            <polyline points={values.map((value, week) => `${x(week)},${y(value)}`).join(" ")} />
            {values.map((value, week) => (
              <g key={week}>
                <circle cx={x(week)} cy={y(value)} r={4} />
                <circle className="path-target" cx={x(week)} cy={y(value)} r={12}>
                  <title>{`${week === 0 ? "Start" : `Week ${week}`}, ${label}: ${value.toFixed(1)}`}</title>
                </circle>
              </g>
            ))}
          </g>
        ))}
      </svg>
    </>
  );
}
