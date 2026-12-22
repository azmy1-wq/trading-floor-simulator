import {
  CandlestickSeries,
  createChart,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
} from "lightweight-charts";
import { useEffect, useRef, useSyncExternalStore } from "react";
import type { Bar } from "./api";

/** Line colours, told apart by people with colour blindness. `styles.css` repeats them for legends. */
export type Tone = "grey" | "blue" | "orange" | "aqua";

const LIGHT = {
  text: "#5a6575", grid: "#e9edf2", up: "#2a78d6", down: "#c23b22",
  grey: "#7a8494", blue: "#2a78d6", orange: "#f47230", aqua: "#00b894",
};
const DARK = {
  text: "#9aa6b6", grid: "#262e39", up: "#5b9ef0", down: "#e8705a",
  grey: "#8b96a6", blue: "#5b9ef0", orange: "#e76624", aqua: "#00a888",
};

const dark = window.matchMedia?.("(prefers-color-scheme: dark)");

function useColors() {
  const isDark = useSyncExternalStore(
    (notify) => {
      dark?.addEventListener("change", notify);
      return () => dark?.removeEventListener("change", notify);
    },
    () => dark?.matches ?? false,
  );
  return isDark ? DARK : LIGHT;
}

export interface Line {
  tone: Tone;
  points: { date: string; value: number }[];
}

export const closingLine = (bars: Bar[], tone: Tone = "blue"): Line => ({
  tone,
  points: bars.map(({ date, close }) => ({ date, value: close })),
});

const NONE: never[] = [];

interface Props {
  label: string;
  candles?: Bar[];
  /** Drawn in order, the last one on top. Keep the same array while the data is the same. */
  lines?: Line[];
  /** Horizontal guides, for example the levels 30 and 70. */
  levels?: number[];
  digits: number;
  height: number;
  /** Small charts have no room for it: the page then credits TradingView in text. */
  logo?: boolean;
  /** Changing it shows the whole period again. Null while its prices are loading. */
  period: string | null;
  onHover?: (date: string | null) => void;
}

/** Daily prices as candles, lines, or both, on one scale. */
export function Chart({
  label, candles = NONE, lines = NONE, levels = NONE, digits, height, period, logo = true, onHover,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const candleSeries = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const lineSeries = useRef<ISeriesApi<"Line">[]>([]);
  const shownPeriod = useRef<string | null>(null);
  const colors = useColors();
  // The chart is built again only when its make-up changes, not at each new price.
  const tones = lines.map(({ tone }) => tone).join(" ");
  const guides = levels.join(" ");
  const hasCandles = candles.length > 0;

  useEffect(() => {
    if (!container.current) return;
    const created = createChart(container.current, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: colors.text, attributionLogo: logo },
      grid: { vertLines: { visible: false }, horzLines: { color: colors.grid } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false, minBarSpacing: 0.05 },
      localization: { locale: "en-GB" },
      // The page must keep scrolling when the pointer is over a chart.
      handleScroll: { mouseWheel: false },
      handleScale: { mouseWheel: false },
    });
    const priceFormat = { type: "price" as const, precision: digits, minMove: 10 ** -digits };
    candleSeries.current = hasCandles
      ? created.addSeries(CandlestickSeries, {
          priceFormat, upColor: colors.up, downColor: colors.down, borderVisible: false,
          wickUpColor: colors.up, wickDownColor: colors.down,
        })
      : null;
    const names = tones.split(" ").filter(Boolean) as Tone[];
    lineSeries.current = names.map((tone) =>
      created.addSeries(LineSeries, {
        priceFormat, color: colors[tone], lineWidth: 2,
        lastValueVisible: names.length === 1 && !hasCandles,
        priceLineVisible: names.length === 1 && !hasCandles && guides === "",
      }),
    );
    for (const price of guides.split(" ").filter(Boolean).map(Number)) {
      lineSeries.current[0]?.createPriceLine({ price, color: colors.grey, lineWidth: 1, lineStyle: 2, axisLabelVisible: true });
    }
    created.subscribeCrosshairMove(({ time }) => onHover?.(typeof time === "string" ? time : null));
    chart.current = created;
    shownPeriod.current = null;
    return () => created.remove();
  }, [colors, hasCandles, tones, guides, digits, logo, onHover]);

  useEffect(() => {
    candleSeries.current?.setData(candles.map(({ date, open, high, low, close }) => ({
      time: date, open, high, low, close,
    })));
    lines.forEach(({ points }, index) =>
      lineSeries.current[index]?.setData(points.map(({ date, value }) => ({ time: date, value }))),
    );
    const drawn = candles.length > 0 || lines.some(({ points }) => points.length > 0);
    if (drawn && period !== null && shownPeriod.current !== period) {
      chart.current?.timeScale().fitContent();
      shownPeriod.current = period;
    }
  }, [candles, lines, period, colors, hasCandles, tones, guides, digits, logo, onHover]);

  return <div ref={container} className="chart" role="img" aria-label={label} style={{ height }} />;
}

/** The colour of a line, next to its name. */
export function Key({ tone }: { tone: Tone }) {
  return <span className={`key key-${tone}`} aria-hidden="true" />;
}
