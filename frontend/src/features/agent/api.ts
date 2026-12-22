import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import type { AssetPrediction, ModelSummary } from "../ai/api";
import type { Backtest, Result } from "../backtests/api";
import { PORTFOLIOS } from "../portfolio/api";
import { percent, ratio } from "../portfolio/format";

export type Action = "buy" | "sell" | "hold";
export type Regime = "rising" | "falling" | "nervous";
export type StrategyName = "follow" | "rebound" | "protect";

/** Fractions: 0.1 is 10%. */
export interface Settings {
  margin: number;
  position_share: number;
  max_invested: number;
  stop_loss: number;
}

export interface Judgement {
  count: number;
  average_return: number;
  right_share: number;
}

export interface Agent {
  id: number;
  portfolio_id: number;
  status: "running" | "stopped";
  settings: Settings;
  last_day: string | null;
  record: {
    buy: Judgement | null;
    sell: Judgement | null;
    everything: number | null;
    ratings: number;
    average_rating: number | null;
  };
}

export interface MarketState {
  as_of: string;
  regime: Regime;
  strategy: StrategyName;
  volatility: number | null;
  distance: number | null;
}

export interface AgentState {
  agent: Agent | null;
  market: MarketState | null;
  model: ModelSummary | null;
}

export interface Decision {
  id: number;
  day: string;
  symbol: string;
  name: string;
  action: Action;
  regime: Regime;
  strategy: StrategyName;
  probability: number;
  usual: number;
  order_status: "filled" | "rejected" | null;
  result: number | null;
  rating: number | null;
}

export interface Check {
  name: string;
  passed: boolean;
  value: number | null;
  level: number | null;
}

export interface DecisionDetail extends Decision {
  checks: Check[];
  order: {
    status: string;
    quantity: number;
    price: number | null;
    fees: number | null;
    risk_decision: "accept" | "warn" | "reject" | null;
    risk_reasons: string[];
  } | null;
  base_probability: number | null;
  steps: AssetPrediction["steps"];
}

export interface AgentTest {
  dates: string[];
  initial_cash: number;
  costs: Backtest["costs"];
  risk_free_rate: number;
  curves: { name: "agent" | "equal_parts" | "market"; values: number[]; metrics: Result["metrics"] }[];
  regimes: Partial<Record<Regime, number>>;
  assets: number;
  model: ModelSummary;
}

export const REGIMES: Record<Regime, string> = {
  rising: "Calm and rising",
  falling: "Calm and falling",
  nervous: "Nervous",
};

export const STRATEGIES: Record<StrategyName, { title: string; rule: string }> = {
  follow: {
    title: "Follow the rise",
    rule: "Buy assets with a strong prediction that are already above their 50-day average.",
  },
  rebound: {
    title: "Buy rebounds",
    rule: "Buy only assets that have fallen a lot (RSI under 40) and have a strong prediction, with half the usual amount.",
  },
  protect: {
    title: "Protect the money",
    rule: "Buy nothing, and sell sooner: as soon as a prediction is below the usual one.",
  },
};

const points = (value: number) => `${value > 0 ? "+" : ""}${(value * 100).toFixed(1).replace("-", "−")} points`;

interface CheckText {
  label: string;
  show?: (value: number) => string;
  needs: string;
}
/** What each condition means. `needs` stands before the level, when there is one. */
export const CHECKS: Record<string, CheckText> = {
  strong: { label: "Prediction compared with the usual share of rises", show: points, needs: "At least" },
  weak: { label: "Prediction compared with the usual share of rises", show: points, needs: "To sell, at most" },
  above_average: { label: "Price compared with its 50-day average", show: (value) => percent(value), needs: "Above" },
  oversold: { label: "RSI (14 days)", show: (value) => value.toFixed(0), needs: "Under" },
  calm: { label: "State of the market", needs: "No purchase while the market is nervous" },
  usual_day: { label: "Last day of the asset", needs: "Not an unusual day" },
  news: { label: "Average tone of its articles, from −1 to 1", show: ratio, needs: "Above" },
  patience: { label: "Last sale by the agent", needs: "More than 7 days ago" },
  open: { label: "Market of the asset", needs: "Open today" },
  room: { label: "Room left under the limits", show: (value) => percent(value), needs: "At least" },
};

const AGENT = ["agent"];

/** `marketTime` reads everything again at each market update. */
export function useAgent(marketTime: string | undefined) {
  return useQuery({
    queryKey: [...AGENT, "state", marketTime],
    queryFn: () => api<AgentState>("/agent"),
    enabled: marketTime !== undefined,
    placeholderData: keepPreviousData,
    gcTime: 10_000,
  });
}

export function useDecisions(actions: Action[], offset: number, limit: number, marketTime: string) {
  const filter = actions.map((action) => `&action=${action}`).join("");
  return useQuery({
    queryKey: [...AGENT, "decisions", filter, offset, marketTime],
    queryFn: () => api<{ total: number; items: Decision[] }>(`/agent/decisions?offset=${offset}&limit=${limit}${filter}`),
    placeholderData: keepPreviousData,
    gcTime: 10_000,
  });
}

export function useDecision(id: number) {
  return useQuery({
    queryKey: [...AGENT, "decision", id],
    queryFn: () => api<DecisionDetail>(`/agent/decisions/${id}`),
  });
}

/** Any change of the agent. Its portfolio can change too. */
export function useAgentChange<Body = undefined>(method: "POST" | "PUT", path: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Body) => api<unknown>(`/agent${path}`, { method, body }),
    onSettled: () =>
      Promise.all([AGENT, PORTFOLIOS].map((queryKey) => queryClient.invalidateQueries({ queryKey }))),
  });
}
