import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { percent, ratio } from "../portfolio/format";

export interface ModelSummary {
  version: number;
  trained_until: string;
  horizon_days: number;
  is_synthetic: boolean;
  is_useful: boolean;
}

export interface TrackRecord {
  count: number;
  right_share: number;
  up_share: number;
}

export interface Predictions {
  model: ModelSummary | null;
  record: TrackRecord | null;
  predictions: { symbol: string; name: string; as_of: string; probability: number; main_variable: string }[];
}

export interface AssetPrediction {
  as_of: string;
  probability: number;
  base_probability: number;
  steps: { name: string; value: number; effect: number }[];
  past: { as_of: string; probability: number; actual_return: number | null }[];
  record: TrackRecord | null;
  model: ModelSummary;
}

/** `move`, `volume` and `range` count how many times the usual. */
export interface Anomaly {
  symbol: string;
  name: string;
  date: string;
  daily_return: number;
  move: number;
  volume: number;
  range: number;
}

export interface Scores {
  accuracy: number;
  balanced_accuracy: number;
  roc_auc: number;
  brier: number;
}

export interface Version {
  id: number;
  version: number;
  status: "active" | "archived";
  algorithm: string;
  settings: Record<string, unknown>;
  metrics: Record<string, unknown>;
  trained_until: string | null;
  created_at: string;
  dataset: {
    version: number;
    description: string;
    first_day: string;
    last_day: string;
    row_count: number;
    checksum: string;
    is_synthetic: boolean;
  } | null;
}

export interface Model {
  code: "trend" | "anomaly" | "news_tone" | "bad_loans";
  name: string;
  description: string;
  versions: Version[];
  importance: { name: string; size: number; loss: number }[];
}

export interface Models {
  models: Model[];
  last_training: { status: "queued" | "running" | "done" | "failed"; error: string | null; created_at: string } | null;
}

export interface AssetTone {
  symbol: string;
  name: string;
  positive: number;
  neutral: number;
  negative: number;
  score: number;
}

const signed = (value: number, digits = 1) => `${value > 0 ? "+" : ""}${percent(value, digits)}`;

/** What each variable of the trend model means. */
export const VARIABLES: Record<string, { label: string; show: (value: number) => string }> = {
  return_1: { label: "Change in 1 day", show: signed },
  return_5: { label: "Change in 5 days", show: signed },
  return_20: { label: "Change in 20 days", show: signed },
  return_60: { label: "Change in 60 days", show: signed },
  volatility: { label: "Volatility over 20 days", show: (value) => percent(value) },
  volatility_change: { label: "Volatility, 20 days against 60", show: (value) => `${ratio(value)} times` },
  distance_50: { label: "Gap with the 50-day average", show: signed },
  distance_200: { label: "Gap with the 200-day average", show: signed },
  rsi: { label: "RSI (14 days)", show: (value) => value.toFixed(0) },
  macd_gap: { label: "MACD minus its signal, share of the price", show: (value) => signed(value, 2) },
  band_position: { label: "Place between the Bollinger bands", show: (value) => `${percent(value, 0)} of the way up` },
  market_return_5: { label: "S&P 500, change in 5 days", show: signed },
  market_return_20: { label: "S&P 500, change in 20 days", show: signed },
  rate_change: { label: "US 10-year rate, change in 20 days", show: (value) => `${ratio(value)} points` },
  fear_index: { label: "Fear index (VIX)", show: (value) => value.toFixed(1) },
};
/** Variables of the model of bad loans. */
const ECONOMY: Record<string, string> = {
  gdp: "Growth below the country's usual one",
  unemployment: "Rise of unemployment in the year",
  interest_rate: "Rise of the lending rate in the year",
  starting_level: "Bad loans one year before",
};
export const variableName = (name: string) => VARIABLES[name]?.label ?? ECONOMY[name] ?? name;

/** Close to one half, the model does not choose a side. */
export function direction(probability: number): string {
  if (probability >= 0.55) return "Rise";
  if (probability <= 0.45) return "Fall";
  return "No clear direction";
}

/** `marketDate` reads the predictions again when a new market day starts. */
export function usePredictions(marketDate: string | undefined) {
  return useQuery({
    queryKey: ["predictions", marketDate],
    queryFn: () => api<Predictions>("/predictions"),
    enabled: marketDate !== undefined,
    placeholderData: keepPreviousData,
    // Until the first training ends, nothing else announces the result.
    refetchInterval: ({ state }) => (state.data?.model === null ? 5000 : false),
  });
}

export function useAssetPrediction(symbol: string, marketDate: string | undefined) {
  return useQuery({
    queryKey: ["prediction", symbol, marketDate],
    queryFn: () => api<AssetPrediction | null>(`/predictions/${encodeURIComponent(symbol)}`),
    enabled: marketDate !== undefined,
    placeholderData: (previous, query) => (query?.queryKey[1] === symbol ? previous : undefined),
  });
}

export function useAnomalies(marketDate: string | undefined, days: number, symbol?: string) {
  const filter = symbol ? `&symbol=${encodeURIComponent(symbol)}` : "";
  return useQuery({
    queryKey: ["anomalies", symbol ?? "", days, marketDate],
    queryFn: () => api<Anomaly[]>(`/anomalies?days=${days}${filter}`),
    enabled: marketDate !== undefined,
    placeholderData: (previous, query) => (query?.queryKey[1] === (symbol ?? "") ? previous : undefined),
  });
}

export function useTones() {
  return useQuery({ queryKey: ["news-tones"], queryFn: () => api<AssetTone[]>("/news/tones") });
}

const MODELS = ["models"];
const isBusy = (data: Models | undefined) =>
  data?.last_training?.status === "queued" || data?.last_training?.status === "running";

export function useModels() {
  const query = useQuery({
    queryKey: MODELS,
    queryFn: () => api<Models>("/models"),
    refetchInterval: ({ state }) => (isBusy(state.data) ? 2000 : 30_000),
  });
  return { ...query, isBusy: isBusy(query.data) };
}

/** Train again, or activate a version. Predictions then change too. */
export function useModelCommand() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (path: string) => api<unknown>(`/admin/models${path}`, { method: "POST" }),
    onSettled: () =>
      Promise.all(
        [MODELS, ["predictions"], ["prediction"], ["anomalies"]].map((queryKey) =>
          queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  });
}
