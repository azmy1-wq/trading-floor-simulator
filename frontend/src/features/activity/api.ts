import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import type { OrderType, Side } from "../orders/api";
import { PORTFOLIOS } from "../portfolio/api";

export interface ActivityEvent {
  id: string;
  kind: "opened" | "deposit" | "trade" | "refused" | "coupon";
  portfolio_id: number;
  portfolio: string;
  symbol: string | null;
  side: Side | null;
  order_type: OrderType | null;
  origin: "user" | "agent" | "system" | null;
  quantity: number | null;
  price: number | null;
  amount: number | null;
  realised_pnl: number | null;
  reasons: string[];
  market_time: string;
  created_at: string;
  is_new: boolean;
}

interface Activity {
  unread: number;
  events: ActivityEvent[];
}

/** Part of the portfolios: any order reads it again. */
const ACTIVITY = [...PORTFOLIOS, "activity"];

export function useActivity(limit: number, portfolioId?: number) {
  return useQuery({
    queryKey: [...ACTIVITY, limit, portfolioId ?? null],
    queryFn: () => api<Activity>(`/activity?limit=${limit}${portfolioId === undefined ? "" : `&portfolio_id=${portfolioId}`}`),
    refetchInterval: 15_000,
  });
}

/** The counter goes to zero. The events keep their mark until the next reading. */
export function useMarkSeen() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<undefined>("/activity/seen", { method: "POST" }),
    onSuccess: () =>
      queryClient.setQueriesData<Activity>({ queryKey: ACTIVITY }, (data) => data && { ...data, unread: 0 }),
  });
}
