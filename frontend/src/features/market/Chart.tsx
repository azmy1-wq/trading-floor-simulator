import {
  AreaSeries,
  CandlestickSeries,
  createChart,
  HistogramSeries,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";
import { useTheme } from "../../lib/theme";
import type { Bar } from "./api";

/** Series colours, checked for colour blindness. `styles/tokens.css` repeats them for legends. */
export type Tone = "grey" | "blue" | "orange" | "aqua";

const LIGHT = {
  text: "#5a6370", grid: "#eceef1", up: "#007a56", down: "#c9283d",
  grey: "#7a8494", blue: "#2463d1", orange: "#c2620c", aqua: "#0b8a7a",
};
const DARK = {
  text: "#98a1ae", grid: "#262a31", up: "#00c087", down: "#f6465d",
  grey: "#8391a5", blue: "#4c8dff", orange: "#d4772a", aqua: "#12a594",
};

// Days are given as "2026-01-06" and moments as "2026-01-06T10:00:00", both in market time.
const toTime = (date: string): Time =>
  date.includes("T") ? ((Date.parse(`${date}Z`) / 1000) as UTCTimestamp) : date;
const fromTime = (time: unknown): string | null => {
  if (typeof time === "string") return time;
  return typeof time === "number" ? new Date(time * 1000).toISOString().slice(0, 19) : null;
};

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
  /** Gains and losses, as columns around zero. */
  columns?: { date: string; value: number }[];
  /** Fills the space under the last line. */
  area?: boolean;
  /** Shows the exchanged volume under the candles. */
  volume?: boolean;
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
  label, candles = NONE, lines = NONE, columns = NONE, levels = NONE, area = false, volume = false, digits, height, period,
  logo = true, onHover,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const candleSeries = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const lineSeries = useRef<ISeriesApi<"Line" | "Area">[]>([]);
  const shownPeriod = useRef<string | null>(null);
  const columnSeries = useRef<ISeriesApi<"Histogram"> | null>(null);
  const volumeSeries = useRef<ISeriesApi<"Histogram"> | null>(null);
  const colors = useTheme() === "dark" ? DARK : LIGHT;
  // The chart is built again only when its make-up changes, not at each new price.
  const tones = lines.map(({ tone }) => tone).join(" ");
  const guides = levels.join(" ");
  const hasCandles = candles.length > 0;
  const hasColumns = columns.length > 0;
  const hasVolume = volume && candles.some((bar) => bar.volume !== null);
  const isIntraday = lines.some(({ points }) => points[0]?.date.includes("T"));

  useEffect(() => {
    if (!container.current) return;
    const created = createChart(container.current, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: colors.text, attributionLogo: logo, fontFamily: "'IBM Plex Sans Variable', system-ui, sans-serif" },
      grid: { vertLines: { visible: false }, horzLines: { color: colors.grid } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false, minBarSpacing: 0.05, timeVisible: isIntraday, secondsVisible: false },
      localization: {
        locale: "en-GB",
        priceFormatter: (value: number) => value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }),
      },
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
    lineSeries.current = names.map((tone, index) => {
      const options = {
        priceFormat, lineWidth: 2 as const,
        lastValueVisible: names.length === 1 && !hasCandles,
        priceLineVisible: names.length === 1 && !hasCandles && guides === "",
      };
      return area && index === names.length - 1
        ? created.addSeries(AreaSeries, {
            ...options, lineColor: colors[tone], topColor: `${colors[tone]}40`, bottomColor: `${colors[tone]}00`,
          })
        : created.addSeries(LineSeries, { ...options, color: colors[tone] });
    });
    columnSeries.current = hasColumns
      ? created.addSeries(HistogramSeries, { priceFormat, priceLineVisible: false, lastValueVisible: false })
      : null;
    volumeSeries.current = null;
    if (hasVolume) {
      const series = created.addSeries(HistogramSeries, {
        priceFormat: { type: "volume" }, priceScaleId: "volume", color: `${colors.grey}55`,
        priceLineVisible: false, lastValueVisible: false,
      });
      created.priceScale("volume").applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
      created.priceScale("right").applyOptions({ scaleMargins: { top: 0.06, bottom: 0.2 } });
      volumeSeries.current = series;
    }
    for (const price of guides.split(" ").filter(Boolean).map(Number)) {
      lineSeries.current[0]?.createPriceLine({ price, color: colors.grey, lineWidth: 1, lineStyle: 2, axisLabelVisible: true });
    }
    created.subscribeCrosshairMove(({ time }) => onHover?.(fromTime(time)));
    // A chart that changes width shows its whole period again.
    created.timeScale().subscribeSizeChange(() => created.timeScale().fitContent());
    chart.current = created;
    shownPeriod.current = null;
    return () => created.remove();
  }, [colors, hasCandles, hasColumns, hasVolume, isIntraday, area, tones, guides, digits, logo, onHover]);

  useEffect(() => {
    candleSeries.current?.setData(candles.map(({ date, open, high, low, close }) => ({
      time: date, open, high, low, close,
    })));
    lines.forEach(({ points }, index) =>
      lineSeries.current[index]?.setData(points.map(({ date, value }) => ({ time: toTime(date), value }))),
    );
    columnSeries.current?.setData(
      columns.map(({ date, value }) => ({ time: toTime(date), value, color: value < 0 ? colors.down : colors.up })),
    );
    volumeSeries.current?.setData(candles.flatMap(({ date, volume: traded }) => (traded ? [{ time: date, value: traded }] : [])));
    const drawn = candles.length > 0 || columns.length > 0 || lines.some(({ points }) => points.length > 0);
    if (drawn && period !== null && shownPeriod.current !== period) {
      chart.current?.timeScale().fitContent();
      shownPeriod.current = period;
    }
  }, [candles, lines, columns, period, colors, hasCandles, hasColumns, hasVolume, isIntraday, area, tones, guides, digits, logo, onHover]);

  return <div ref={container} className="chart" role="img" aria-label={label} style={{ height }} />;
}

/** The colour of a line, next to its name. */
export function Key({ tone }: { tone: Tone }) {
  return <span className={`key key-${tone}`} aria-hidden="true" />;
}
