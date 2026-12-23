import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { api, getAccessToken } from "../../lib/api";
import { useAuth } from "../auth/AuthContext";

export type AssetClass = "stock" | "bond" | "commodity" | "currency";

export interface Clock {
  /** New York time inside the simulation, without time zone. */
  market_time: string;
  status: "running" | "paused" | "finished";
}

export interface Quote {
  symbol: string;
  name: string;
  asset_class: AssetClass;
  sector: string | null;
  currency: string;
  unit: string;
  price: number;
  previous_close: number | null;
  change_percent: number | null;
  day_open: number;
  day_high: number;
  day_low: number;
  is_trading: boolean;
  source: string;
}

export interface Market {
  clock: Clock | null;
  quotes: Quote[];
}

export interface Bar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
}

export interface Accounts {
  period_end: string;
  published_at: string;
  revenue: number | null;
  net_income: number | null;
  total_assets: number | null;
  total_debt: number | null;
  equity: number | null;
  shares: number | null;
  eps: number | null;
  source: string;
}

export interface AssetDetails {
  quote: Quote;
  bond: {
    issuer: string;
    face_value: number;
    coupon_rate: number;
    coupon_frequency: number;
    maturity_date: string;
    modified_duration: number | null;
  } | null;
  accounts: Accounts[];
}

export interface Series {
  code: string;
  name: string;
  unit: string;
  source: string | null;
  observations: { date: string; value: number }[];
}

export interface DataStatus {
  clock: Clock | null;
  /** What remains of the replay. */
  days_left: number;
  seconds_left: number;
  worker_alive: boolean;
  assets: {
    id: number;
    symbol: string;
    name: string;
    asset_class: AssetClass;
    is_active: boolean;
    source: string | null;
    days: number;
    first_date: string | null;
    last_date: string | null;
  }[];
  jobs: {
    id: number;
    status: "queued" | "running" | "done" | "failed";
    result: Record<string, unknown> | null;
    error: string | null;
    created_at: string;
    finished_at: string | null;
  }[];
}

const MARKET = ["market"];
const readMarket = () => api<Market>("/market");

/** Current quotes. `useMarketFeed` keeps them up to date. */
export function useMarket() {
  const { can } = useAuth();
  return useQuery({ queryKey: MARKET, queryFn: readMarket, enabled: can("market.read") });
}

/** Quotes pushed by the server, used once for all pages. Polling takes over if the push stops. */
export function useMarketFeed() {
  const queryClient = useQueryClient();

  useEffect(() => {
    let socket: WebSocket | null = null;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let ended = false;

    const connect = () => {
      const token = getAccessToken();
      if (!token) return;
      socket = new WebSocket(`${location.origin.replace(/^http/, "ws")}/api/v1/market/live`);
      socket.onopen = () => socket?.send(token);
      socket.onmessage = (event: MessageEvent<string>) =>
        queryClient.setQueryData(MARKET, JSON.parse(event.data) as Market);
      socket.onclose = () => {
        if (!ended) retry = setTimeout(reconnect, 3000);
      };
    };
    const reconnect = async () => {
      // A normal request renews the access token if it has expired.
      await queryClient.fetchQuery({ queryKey: MARKET, queryFn: readMarket, retry: false }).catch(() => undefined);
      if (!ended) connect();
    };
    connect();
    return () => {
      ended = true;
      clearTimeout(retry);
      socket?.close();
    };
  }, [queryClient]);

  useQuery({ queryKey: MARKET, queryFn: readMarket, refetchInterval: 15_000 });
}

/** What visitors see: the same replay, without an account. */
export function usePublicMarket() {
  return useQuery({ queryKey: ["public-market"], queryFn: () => api<Market>("/public/market"), refetchInterval: 15_000 });
}

export function usePublicBars(symbol: string | undefined, days: number, marketDate: string | undefined) {
  return useQuery({
    queryKey: ["public-bars", symbol, days, marketDate],
    queryFn: () => api<Bar[]>(`/public/market/${encodeURIComponent(symbol ?? "")}/bars?days=${days}`),
    enabled: symbol !== undefined && marketDate !== undefined,
    placeholderData: (previous, query) => (query?.queryKey[1] === symbol ? keepPreviousData(previous) : undefined),
  });
}

/** The last session of an asset, step by step. */
export function useIntraday(symbol: string, marketTime: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ["intraday", symbol, marketTime],
    queryFn: () => api<{ time: string; price: number }[]>(`/market/assets/${encodeURIComponent(symbol)}/intraday`),
    enabled: enabled && marketTime !== undefined,
    placeholderData: (previous, query) => (query?.queryKey[1] === symbol ? keepPreviousData(previous) : undefined),
  });
}

/** `marketDate` reloads the history when a new market day starts. */
export function useBars(symbol: string, days: number, marketDate: string | undefined) {
  return useQuery({
    queryKey: ["bars", symbol, days, marketDate],
    queryFn: () => api<Bar[]>(`/market/assets/${encodeURIComponent(symbol)}/bars?days=${days}`),
    enabled: marketDate !== undefined,
    // Keep the chart in place, but never show another asset's prices.
    placeholderData: (previous, query) =>
      query?.queryKey[1] === symbol ? keepPreviousData(previous) : undefined,
  });
}

export function useAssetDetails(symbol: string, marketDate: string | undefined) {
  return useQuery({
    queryKey: ["asset", symbol, marketDate],
    queryFn: () => api<AssetDetails>(`/market/assets/${encodeURIComponent(symbol)}`),
    placeholderData: (previous, query) =>
      query?.queryKey[1] === symbol ? keepPreviousData(previous) : undefined,
  });
}

export function useEconomy(days: number) {
  return useQuery({
    queryKey: ["economy", days],
    queryFn: () => api<Series[]>(`/market/economy?days=${days}`),
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
  });
}

export function useDataStatus() {
  return useQuery({
    queryKey: ["data-status"],
    queryFn: () => api<DataStatus>("/admin/data"),
    refetchInterval: 5000,
  });
}

/** Import, replay and asset commands. The result shows in the status. */
export function useDataCommand() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ path, method, body }: { path: string; method: "POST" | "PATCH"; body?: unknown }) =>
      api<unknown>(`/admin/data${path}`, { method, body }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["data-status"] }),
  });
}
