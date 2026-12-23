import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

export interface CardEntry {
  id: number;
  kind: "reward" | "purchase";
  label: string;
  amount: number;
  created_at: string;
}

export interface DemoCard {
  holder: string;
  last_digits: string;
  expires: string;
  /** Name of the learning level. */
  tier: string;
  level: number;
  is_frozen: boolean;
  is_contactless: boolean;
  monthly_limit: number;
  spent_this_month: number;
  /** Promotional demo dollars, not money. */
  balance: number;
  merchants: string[];
  entries: CardEntry[];
}

export interface CardSecrets {
  number: string;
  security_code: string;
}

export const CARD = ["card"];

/** Written wherever an amount of the card is shown. */
export const BALANCE_LABEL = "Demo / Promotional Reward Balance";

export function useCard() {
  return useQuery({ queryKey: CARD, queryFn: () => api<DemoCard>("/card") });
}

/** Settings and demo purchases answer with the new card. */
export function useCardChange() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ path = "", method, body }: { path?: string; method: "PATCH" | "POST"; body: unknown }) =>
      api<DemoCard>(`/card${path}`, { method, body }),
    onSuccess: (card) => queryClient.setQueryData(CARD, card),
  });
}

/** Never kept in the cache of queries: the page forgets it after a moment. */
export function useReveal() {
  return useMutation({ mutationFn: () => api<CardSecrets>("/card/reveal", { method: "POST" }), gcTime: 0 });
}
