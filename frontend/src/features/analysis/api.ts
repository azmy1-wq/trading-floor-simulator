import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";

export interface IndicatorPoint {
  date: string;
  average_20: number | null;
  average_50: number | null;
  average_200: number | null;
  band_low: number | null;
  band_high: number | null;
  rsi: number | null;
  macd: number | null;
  macd_signal: number | null;
  true_range: number | null;
}

export type Indicator = Exclude<keyof IndicatorPoint, "date">;

export interface Ratios {
  period_end: string;
  source: string;
  price_earnings: number | null;
  price_book: number | null;
  return_on_equity: number | null;
  debt_to_equity: number | null;
  net_margin: number | null;
  revenue_growth: number | null;
}

export interface Analysis {
  points: IndicatorPoint[];
  ratios: Ratios | null;
}

/** `marketTime` calculates the current day again at each market update. */
export function useAnalysis(symbol: string, days: number, marketTime: string | undefined) {
  return useQuery({
    queryKey: ["analysis", symbol, days, marketTime],
    queryFn: () => api<Analysis>(`/market/assets/${encodeURIComponent(symbol)}/analysis?days=${days}`),
    enabled: marketTime !== undefined,
    placeholderData: (previous, old) => (old?.queryKey[1] === symbol ? previous : undefined),
    gcTime: 10_000,
  });
}
