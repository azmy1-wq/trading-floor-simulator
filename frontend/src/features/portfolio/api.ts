import { useMutation, useQuery, useQueryClient, type Query, type UseQueryResult } from "@tanstack/react-query";
import { api } from "../../lib/api";
import type { AssetClass } from "../market/api";

export interface PortfolioSummary {
  id: number;
  name: string;
  purpose: "personal" | "exercise" | "challenge" | "agent";
}

export interface Position {
  id: number;
  symbol: string;
  name: string;
  asset_class: AssetClass;
  quantity: number;
  average_cost: number | null;
  price: number;
  /** Interest since the last coupon of a bond. Part of the value, not of the price. */
  accrued_interest: number;
  value: number;
  unrealised_pnl: number;
  realised_pnl: number;
  stop_loss: number | null;
  take_profit: number | null;
  opened_at: string;
  closed_at: string | null;
}

export interface Portfolio extends PortfolioSummary {
  initial_cash: number;
  cash: number;
  total_value: number;
  total_pnl: number;
  total_return: number;
  day_pnl: number;
  realised_pnl: number;
  unrealised_pnl: number;
  open_positions: Position[];
  closed_positions: Position[];
}

export interface PerformancePoint {
  date: string;
  value: number;
  benchmark: number | null;
}

/** The start of the key of everything that depends on a portfolio. */
export const PORTFOLIOS = ["portfolios"];

export function usePortfolios() {
  return useQuery({ queryKey: PORTFOLIOS, queryFn: () => api<PortfolioSummary[]>("/portfolios") });
}

/**
 * Something that belongs to a portfolio and changes with the market.
 * `marketTime` reloads it at each market update, without hiding the previous values.
 */
export function usePortfolioData<T>(id: number, path: string, marketTime: string, enabled = true) {
  const query = useQuery<unknown>({
    queryKey: [...PORTFOLIOS, id, path, marketTime],
    queryFn: () => api<T>(`/portfolios/${id}${path}`),
    enabled,
    placeholderData: (previous: unknown, old: Query<unknown> | undefined) =>
      old?.queryKey[1] === id && old.queryKey[2] === path ? previous : undefined,
    gcTime: 10_000,
  });
  return query as UseQueryResult<T>;
}

/** Any change of a portfolio. Everything shown about portfolios is then read again. */
export function usePortfolioChange<T = undefined>() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ path, method, body }: { path: string; method: "POST" | "PUT" | "PATCH"; body?: unknown }) =>
      api<T>(`/portfolios${path}`, { method, body }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: PORTFOLIOS }),
  });
}
