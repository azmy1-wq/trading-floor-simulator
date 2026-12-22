import {
  CandlestickSeries,
  createChart,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
} from "lightweight-charts";
import { useEffect, useRef, useSyncExternalStore } from "react";
import type { Bar } from "./api";

const LIGHT = { text: "#5a6575", grid: "#e9edf2", up: "#2a78d6", down: "#c23b22", other: "#7a8494" };
const DARK = { text: "#9aa6b6", grid: "#262e39", up: "#5b9ef0", down: "#e8705a", other: "#8b96a6" };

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

interface Props {
  label: string;
  bars: Bar[];
  /** A second line, in grey, on the same scale. */
  comparison?: Bar[];
  kind: "candles" | "line";
  digits: number;
  height: number;
  /** Small charts have no room for it: the page then credits TradingView in text. */
  logo?: boolean;
  /** Changing it shows the whole period again. Null while its prices are loading. */
  period: string | null;
  onHover?: (date: string | null) => void;
}

const closes = (bars: Bar[]) => bars.map(({ date, close }) => ({ time: date, value: close }));

/** Daily prices, or a line drawn through the closing values. */
export function Chart({ label, bars, comparison, kind, digits, height, period, logo = true, onHover }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Candlestick"> | ISeriesApi<"Line"> | null>(null);
  const other = useRef<ISeriesApi<"Line"> | null>(null);
  const shownPeriod = useRef<string | null>(null);
  const colors = useColors();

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
    // First, so that the main line is drawn above it.
    other.current = created.addSeries(LineSeries, {
      priceFormat, color: colors.other, lineWidth: 2, lastValueVisible: false, priceLineVisible: false,
    });
    series.current =
      kind === "candles"
        ? created.addSeries(CandlestickSeries, {
            priceFormat, upColor: colors.up, downColor: colors.down, borderVisible: false,
            wickUpColor: colors.up, wickDownColor: colors.down,
          })
        : created.addSeries(LineSeries, { priceFormat, color: colors.up, lineWidth: 2 });
    created.subscribeCrosshairMove(({ time }) => onHover?.(typeof time === "string" ? time : null));
    chart.current = created;
    shownPeriod.current = null;
    return () => created.remove();
  }, [colors, kind, digits, logo, onHover]);

  useEffect(() => {
    if (kind === "candles") {
      (series.current as ISeriesApi<"Candlestick">).setData(bars.map(({ date, ...bar }) => ({
        time: date, open: bar.open, high: bar.high, low: bar.low, close: bar.close,
      })));
    } else {
      (series.current as ISeriesApi<"Line">).setData(closes(bars));
    }
    other.current?.setData(closes(comparison ?? []));
    if (bars.length > 0 && period !== null && shownPeriod.current !== period) {
      chart.current?.timeScale().fitContent();
      shownPeriod.current = period;
    }
  }, [bars, comparison, kind, period, colors, digits, logo, onHover]);

  return <div ref={container} className="chart" role="img" aria-label={label} style={{ height }} />;
}
