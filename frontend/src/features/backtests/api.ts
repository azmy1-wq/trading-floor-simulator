import type { AssetClass } from "../market/api";
import type { Tone } from "../market/Chart";

export type StrategyType = "buy_and_hold" | "average_crossover" | "rsi_reversion" | "momentum";

export interface Summary {
  id: number;
  symbol: string;
  name: string;
  asset_class: AssetClass;
  start_date: string;
  end_date: string;
  created_at: string;
  strategies: StrategyType[];
}

export interface Trade {
  date: string;
  side: "buy" | "sell";
  quantity: number;
  price: number;
  fees: number;
  profit: number | null;
}

export interface Result {
  strategy: { type: StrategyType } & Record<string, number | string>;
  metrics: {
    final_value: number;
    total_return: number;
    annual_return: number;
    volatility: number;
    sharpe_ratio: number | null;
    max_drawdown: number;
    trades: number;
    winning_sales: number;
    sales: number;
    fees: number;
    time_invested: number;
  };
  values: number[];
  trades: Trade[];
}

export interface Backtest extends Summary {
  initial_cash: number;
  costs: { commission: number; half_spread: number; slippage: number };
  risk_free_rate: number;
  dates: string[];
  results: Result[];
}

export interface Setting {
  name: string;
  label: string;
  value: number;
  min: number;
  max: number;
}

/** The limits are those of the server, which checks them again. */
export const STRATEGIES: Record<StrategyType, { title: string; rule: string; tone: Tone; settings: Setting[] }> = {
  buy_and_hold: {
    title: "Buy and hold", tone: "grey", settings: [],
    rule: "Buys on the first day and keeps. A strategy is only useful if it does better than this.",
  },
  average_crossover: {
    title: "Moving average crossover", tone: "blue",
    rule: "Holds the asset while its short average is above its long average.",
    settings: [
      { name: "short", label: "Short average (days)", value: 20, min: 2, max: 100 },
      { name: "long", label: "Long average (days)", value: 50, min: 5, max: 250 },
    ],
  },
  rsi_reversion: {
    title: "RSI reversal", tone: "orange",
    rule: "Buys after a strong fall, sells after a strong rise.",
    settings: [
      { name: "period", label: "RSI (days)", value: 14, min: 2, max: 50 },
      { name: "buy_below", label: "Buy below", value: 30, min: 5, max: 50 },
      { name: "sell_above", label: "Sell above", value: 70, min: 50, max: 95 },
    ],
  },
  momentum: {
    title: "Momentum", tone: "aqua",
    rule: "Holds the asset while its price is higher than some months ago.",
    settings: [{ name: "lookback", label: "Compare with (days ago)", value: 120, min: 5, max: 250 }],
  },
};
export const TYPES = Object.keys(STRATEGIES) as StrategyType[];
