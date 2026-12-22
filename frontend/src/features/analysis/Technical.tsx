import { useMemo, useState } from "react";
import type { Quote } from "../market/api";
import { Chart, Key, type Line, type Tone } from "../market/Chart";
import { decimals, formatPrice } from "../market/format";
import { ratio } from "../portfolio/format";
import type { Indicator, IndicatorPoint } from "./api";

type Drawn = { name: Indicator; label: string; tone: Tone };
export type Overlay = "none" | "averages" | "bands";

const OVERLAYS: { id: Overlay; label: string; lines: Drawn[] }[] = [
  { id: "none", label: "Prices only", lines: [] },
  {
    id: "averages", label: "Moving averages",
    lines: [
      { name: "average_200", label: "200 days", tone: "grey" },
      { name: "average_50", label: "50 days", tone: "aqua" },
      { name: "average_20", label: "20 days", tone: "orange" },
    ],
  },
  {
    id: "bands", label: "Bollinger bands",
    lines: [
      { name: "band_low", label: "lower band", tone: "aqua" },
      { name: "band_high", label: "upper band", tone: "orange" },
    ],
  },
];

const toLine = (points: IndicatorPoint[], { name, tone }: Drawn): Line => ({
  tone,
  points: points.flatMap((point) => (point[name] === null ? [] : [{ date: point.date, value: point[name] }])),
});

const drawnBy = (overlay: Overlay) => OVERLAYS.find(({ id }) => id === overlay)?.lines ?? [];

export function useOverlay(points: IndicatorPoint[] | undefined, overlay: Overlay): Line[] {
  return useMemo(() => drawnBy(overlay).map((line) => toLine(points ?? [], line)), [points, overlay]);
}

export function OverlayPicker({ value, onChange, point, quote }: {
  value: Overlay;
  onChange: (value: Overlay) => void;
  point: IndicatorPoint | undefined;
  quote: Quote;
}) {
  return (
    <>
      <div className="actions" role="group" aria-label="On the chart">
        {OVERLAYS.map(({ id, label }) => (
          <button key={id} type="button" className="secondary" aria-pressed={id === value} onClick={() => onChange(id)}>
            {label}
          </button>
        ))}
      </div>
      {value !== "none" && (
        <p className="legend">
          {drawnBy(value).toReversed().map(({ name, label, tone }) => (
            <span key={name} className="legend-item">
              <Key tone={tone} /> {label} {point?.[name] == null ? "n/a" : formatPrice(point[name], quote.asset_class)}
            </span>
          ))}
        </p>
      )}
    </>
  );
}

const RSI: Drawn[] = [{ name: "rsi", label: "RSI", tone: "blue" }];
const MACD: Drawn[] = [
  { name: "macd_signal", label: "signal", tone: "orange" },
  { name: "macd", label: "MACD", tone: "blue" },
];
const RSI_LEVELS = [30, 70];
const MACD_LEVELS = [0];

function Oscillator({ title, points, drawn, levels, digits, period }: {
  title: string;
  points: IndicatorPoint[];
  drawn: Drawn[];
  levels: number[];
  digits: number;
  period: string | null;
}) {
  const lines = useMemo(() => drawn.map((line) => toLine(points, line)), [points, drawn]);
  const [hovered, setHovered] = useState<string | null>(null);
  const point = points.find(({ date }) => date === hovered) ?? points.at(-1);
  return (
    <div className="card">
      <h3>{title}</h3>
      <p className="legend">
        {drawn.toReversed().map(({ name, label, tone }) => (
          <span key={name} className="legend-item">
            <Key tone={tone} /> {label} {point?.[name]?.toFixed(digits).replace("-", "−") ?? "n/a"}
          </span>
        ))}
      </p>
      <Chart label={title} lines={lines} levels={levels} digits={digits} height={180} logo={false} period={period} onHover={setHovered} />
    </div>
  );
}

/** What each indicator says today. Descriptions, not advice. */
function readings(point: IndicatorPoint, quote: Quote): [name: string, value: string, meaning: string][] {
  const { price } = quote;
  const show = (value: number | null) => (value === null ? "n/a" : formatPrice(value, quote.asset_class));
  const compare = (average: number | null, name: string) =>
    average === null
      ? "Not enough history."
      : `The price is ${price >= average ? "above" : "below"} its ${name}.`;
  const { rsi, macd, macd_signal: signal, band_low: low, band_high: high, true_range: range } = point;
  return [
    ["50-day average", show(point.average_50), `${compare(point.average_50, "50-day average")} It shows the trend of the last months.`],
    ["200-day average", show(point.average_200), `${compare(point.average_200, "200-day average")} It shows the long trend.`],
    [
      "RSI (14 days)", rsi === null ? "n/a" : rsi.toFixed(0),
      rsi === null ? "Not enough history."
        : rsi > 70 ? "Above 70: the price rose fast, some traders expect a pause."
        : rsi < 30 ? "Below 30: the price fell fast, some traders expect a rebound."
        : "Between 30 and 70: no unusual speed.",
    ],
    [
      "MACD", macd === null || signal === null ? "n/a" : `${ratio(macd)} / signal ${ratio(signal)}`,
      macd === null || signal === null ? "Not enough history."
        : macd >= signal ? "Above its signal: the recent movement is getting stronger upwards."
        : "Below its signal: the recent movement is getting weaker.",
    ],
    [
      "Bollinger bands (20 days)", `${show(low)} to ${show(high)}`,
      low === null || high === null ? "Not enough history."
        : price > high ? "The price is above the bands: an unusually strong rise."
        : price < low ? "The price is below the bands: an unusually strong fall."
        : "The price is inside the bands, its usual range.",
    ],
    [
      "Average true range (14 days)", show(range),
      range === null ? "Not enough history." : `On a usual day, the price moves by about ${((range / price) * 100).toFixed(1)}%.`,
    ],
  ];
}

export function Technical({ points, quote, period }: { points: IndicatorPoint[]; quote: Quote; period: string | null }) {
  const last = points.at(-1);
  if (!last) return null;
  const digits = decimals(quote.asset_class);
  return (
    <>
      <h2>Technical analysis</h2>
      <p className="muted">Calculated from past prices only. It describes the price and does not predict it.</p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Indicator</th>
              <th scope="col">Today</th>
              <th scope="col">Meaning</th>
            </tr>
          </thead>
          <tbody>
            {readings(last, quote).map(([name, value, meaning]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td className="nowrap">{value}</td>
                <td className="muted">{meaning}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="cards panels spaced">
        <Oscillator title="RSI, from 0 to 100" points={points} drawn={RSI} levels={RSI_LEVELS} digits={0} period={period} />
        <Oscillator title="MACD and its signal" points={points} drawn={MACD} levels={MACD_LEVELS} digits={digits} period={period} />
      </div>
    </>
  );
}
