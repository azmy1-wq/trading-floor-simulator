import { useCallback, useMemo, useState, type ReactNode } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { useAnalysis } from "../analysis/api";
import { OverlayPicker, useOverlay, type Overlay } from "../analysis/Technical";
import { useBars, useIntraday, type Bar, type Quote } from "./api";
import { Chart, closingLine } from "./Chart";
import { decimals, formatDate, formatPrice } from "./format";
import { PeriodPicker } from "./PeriodPicker";

const NO_BARS: Bar[] = [];

/** The history of an asset. The last bar is the current day: it follows the live price. */
export function useHistory(quote: Quote | undefined, symbol: string, days: number, marketTime: string | undefined) {
  const marketDate = marketTime?.slice(0, 10);
  const history = useBars(symbol, days, marketDate);
  const bars = useMemo<Bar[]>(() => {
    const stored = history.data ?? NO_BARS;
    if (!quote?.is_trading || !marketDate) return stored;
    return [
      ...stored.filter((bar) => bar.date < marketDate),
      { date: marketDate, open: quote.day_open, high: quote.day_high, low: quote.day_low, close: quote.price, volume: null },
    ];
  }, [history.data, quote, marketDate]);
  return { ...history, bars };
}

export function moment(value: string): string {
  return value.includes("T") ? `${formatDate(value)}, ${value.slice(11, 16)}` : formatDate(value);
}

/** Prices of one asset: candles by day, or the steps of the last session. */
export function PriceChart({ quote, marketTime, height = 400, tools }: {
  quote: Quote;
  marketTime: string;
  height?: number;
  tools?: ReactNode;
}) {
  const { symbol, asset_class: type } = quote;
  const [days, setDays] = useState(182);
  const [overlay, setOverlay] = useState<Overlay>("none");
  const [hovered, setHovered] = useState<string | null>(null);
  const onHover = useCallback((date: string | null) => setHovered(date), []);
  const isDay = days === 1;
  const dailyDays = isDay ? 182 : days;
  const { bars, data, error, isPlaceholderData } = useHistory(quote, symbol, dailyDays, marketTime);
  const session = useIntraday(symbol, marketTime, isDay);
  const analysis = useAnalysis(symbol, dailyDays, marketTime);
  const points = analysis.data?.points;
  const overlayLines = useOverlay(points, overlay);
  // A bond has one calculated price a day, so a line shows it better than candles.
  const isBond = type === "bond";
  const lines = useMemo(() => {
    if (isDay) return [{ tone: "blue" as const, points: (session.data ?? []).map(({ time, price }) => ({ date: time, value: price })) }];
    return isBond ? [...overlayLines, closingLine(bars)] : overlayLines;
  }, [isDay, session.data, isBond, bars, overlayLines]);

  const price = (value: number) => formatPrice(value, type);
  const shown = bars.find(({ date }) => date === hovered) ?? bars.at(-1);
  const tick = session.data?.find(({ time }) => time === hovered) ?? session.data?.at(-1);
  const isReady = isDay ? session.data && !session.isPlaceholderData : data && !isPlaceholderData;
  return (
    <>
      <div className="toolbar">
        <PeriodPicker value={days} onChange={setDays} />
        {!isDay && <OverlayPicker value={overlay} onChange={setOverlay} quote={quote} point={points?.find(({ date }) => date === shown?.date) ?? points?.at(-1)} />}
        {tools}
      </div>
      <FormMessage error={isDay ? session.error : (error ?? analysis.error)} />
      <p className="legend">
        {isDay && tick && `${moment(tick.time)}: ${price(tick.price)}`}
        {!isDay && shown && (
          <>
            {formatDate(shown.date)}
            {!isBond && <>: open {price(shown.open)}, high {price(shown.high)}, low {price(shown.low)}</>}
            , {shown.date === marketTime.slice(0, 10) ? "now" : "close"} {price(shown.close)}
            {shown.volume !== null && <>, volume {shown.volume.toLocaleString("en-US", { notation: "compact" })}</>}
          </>
        )}
      </p>
      {!isReady && lines.every((line) => line.points.length === 0) && bars.length === 0 && !error && <Loading />}
      <Chart
        label={`Prices of ${quote.name}`} candles={isDay || isBond ? undefined : bars} lines={lines} area={isDay || isBond} volume
        digits={decimals(type)} height={height} period={isReady ? `${symbol} ${days}` : null} onHover={onHover}
      />
      {isDay && (
        <p className="muted">
          The last session. Movements inside the day are simulated between its real opening, highest, lowest and closing prices.
        </p>
      )}
    </>
  );
}
