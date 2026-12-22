import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";

export interface Overview {
  users: { total: number; locked: number; new_this_week: number; seen_this_week: number };
  activities: { name: string; total: number; this_week: number }[];
  days: Day[];
  platform: {
    worker_is_running: boolean;
    market_date: string | null;
    database_bytes: number;
    simulated_assets: number;
    assets: number;
    waiting_jobs: number;
    failed_jobs_this_week: number;
    models: { name: string; version: number; created_at: string; is_synthetic: boolean | null }[];
    jobs: { id: number; job_type: string; status: string; created_at: string; seconds: number | null; error: string | null }[];
  };
}

export interface Day {
  day: string;
  orders: number;
  simulations: number;
}

export interface UserPerformance {
  id: number;
  username: string;
  status: string;
  last_seen: string | null;
  total_value: number | null;
  total_return: number | null;
  orders: number;
  refused_orders: number;
  lessons: number;
  quizzes_passed: number;
  exercises_passed: number;
  portfolios: { name: string; purpose: string; total_value: number; total_return: number }[];
}

export type Kind = "strategy" | "stress" | "quote" | "scenario" | "recommendation";

export interface Result {
  kind: Kind;
  id: number;
  username: string;
  created_at: string;
  title: string;
  summary: string;
  details: { label: string; value: string }[];
}

export const SUPERVISION = ["supervision"];
export const PAGE = 25;

export function useOverview() {
  return useQuery({
    queryKey: [...SUPERVISION, "overview"],
    queryFn: () => api<Overview>("/admin/supervision"),
    refetchInterval: 10_000,
  });
}

/** One page of a list, with its filters. Empty filters are left out. */
export function usePage<T>(path: string, filters: Record<string, string>, offset: number) {
  const chosen = Object.entries(filters).filter(([, value]) => value !== "");
  const query = new URLSearchParams([...chosen, ["offset", String(offset)], ["limit", String(PAGE)]]);
  return useQuery({
    queryKey: [...SUPERVISION, path, query.toString()],
    queryFn: () => api<{ total: number; items: T[] }>(`/admin/supervision/${path}?${query}`),
    placeholderData: keepPreviousData,
  });
}
