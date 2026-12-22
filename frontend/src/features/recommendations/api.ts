import type { AssetClass } from "../market/api";

export type Profile = "cautious" | "balanced" | "bold";

export interface Measures {
  cash: number;
  volatility: number;
  value_at_risk: number;
  equivalent_holdings: number | null;
}

/** Weights are shares of the portfolio. */
export interface Recommendation {
  id: number;
  portfolio_id: number;
  profile: Profile;
  market_day: string;
  created_at: string;
  total_value: number;
  uses_model: boolean;
  status: "proposed" | "accepted" | "dismissed";
  is_outdated: boolean;
  lines: {
    asset_id: number;
    symbol: string;
    name: string;
    asset_class: AssetClass;
    current: number;
    target: number;
    trade: number;
    volatility: number;
    probability: number | null;
    usual: number | null;
  }[];
  measures: { before: Measures; after: Measures; fees: number };
  results: {
    symbol: string;
    side: "buy" | "sell";
    status: "filled" | "rejected" | "closed";
    quantity: number;
    reasons: string[];
  }[];
}

export const PROFILES: Record<Profile, { title: string; rule: string }> = {
  cautious: { title: "Cautious", rule: "Half of the money stays in cash, and calm assets come first." },
  balanced: { title: "Balanced", rule: "Three quarters of the money are invested." },
  bold: { title: "Bold", rule: "90% of the money is invested, and the predictions weigh more against the risk." },
};
