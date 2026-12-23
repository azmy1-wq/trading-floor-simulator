import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

const WATCHLIST = ["watchlist"];

/** The symbols that the user follows, stored in the account. */
export function useWatchlist() {
  return useQuery({ queryKey: WATCHLIST, queryFn: () => api<string[]>("/watchlist") });
}

export function useWatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ symbol, follow }: { symbol: string; follow: boolean }) =>
      api<string[]>(`/watchlist/${encodeURIComponent(symbol)}`, { method: follow ? "PUT" : "DELETE" }),
    onSuccess: (symbols) => queryClient.setQueryData(WATCHLIST, symbols),
  });
}
