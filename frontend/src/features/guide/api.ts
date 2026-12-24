import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { api } from "../../lib/api";
import type { MissionId } from "./missions";

export type Language = "fr" | "en";
export type TraderName = "fox" | "owl" | "panda";

export interface Progress {
  /** active: on the screen. waiting: proposed on the dashboard. closed: only in Help. */
  status: "active" | "waiting" | "closed";
  /** Active without a mission: the map is open. */
  mission: MissionId | null;
  step: string | null;
  language: Language;
  trader: TraderName;
  medals: MissionId[];
}

const GUIDE = ["guide"];
const NEW: Progress = { status: "waiting", mission: null, step: null, language: "fr", trader: "fox", medals: [] };

type Change = { path: string; method: "PUT" | "POST"; body?: unknown };

/**
 * The progress saved in the account. The screen changes at once and the server follows,
 * so that a slow or lost connection never stops the user.
 */
export function useGuide() {
  const queryClient = useQueryClient();
  const { data: progress, isPending } = useQuery({
    queryKey: GUIDE,
    queryFn: () => api<Progress | null>("/guide"),
    // The copy of this browser is the newest until the page is loaded again.
    staleTime: Infinity,
  });
  const { mutate: send } = useMutation({
    mutationFn: ({ path, method, body }: Change) => api<Progress>(path, { method, body }),
    // One after the other: an old step never replaces a new one.
    scope: { id: "guide" },
    retry: 5,
  });
  const save = useCallback((change: Partial<Progress>) => {
    const next = { ...(queryClient.getQueryData<Progress | null>(GUIDE) ?? NEW), ...change };
    // An answer still on its way would bring the old step back.
    void queryClient.cancelQueries({ queryKey: GUIDE });
    queryClient.setQueryData(GUIDE, next);
    const { status, mission, step, language } = next;
    send({ path: "/guide", method: "PUT", body: { status, mission, step, language } });
  }, [queryClient, send]);
  const win = useCallback((mission: MissionId) => {
    const old = queryClient.getQueryData<Progress | null>(GUIDE) ?? NEW;
    const medals = old.medals.includes(mission) ? old.medals : [...old.medals, mission];
    queryClient.setQueryData(GUIDE, { ...old, status: "active", mission: null, step: null, medals });
    send({ path: `/guide/medals/${mission}`, method: "POST" });
  }, [queryClient, send]);
  return { progress, isPending, save, win };
}
