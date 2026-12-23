import { formatDate } from "../../lib/dates";

export type Side = "buy" | "sell";
export type OrderType = "market" | "limit" | "stop_loss" | "take_profit";
export type Decision = "accept" | "warn" | "reject";

export interface Order {
  id: number;
  symbol: string;
  side: Side;
  order_type: OrderType;
  quantity: number;
  trigger_price: number | null;
  status: "pending" | "filled" | "rejected" | "cancelled";
  origin: "user" | "agent" | "system";
  decision: Decision | null;
  reasons: string[];
  market_time: string;
}

export interface Preview {
  waiting: boolean;
  price: number;
  amount: number;
  accrued_interest: number;
  fees: number;
  cash_after: number;
  decision: Decision;
  reasons: string[];
}

export interface TransactionPage {
  total: number;
  items: {
    id: number;
    symbol: string;
    side: Side;
    order_type: OrderType;
    quantity: number;
    price: number;
    amount: number;
    fees: number;
    realised_pnl: number | null;
    market_time: string;
  }[];
}

export const TYPES: Record<OrderType, string> = {
  market: "At market price",
  limit: "Limit",
  stop_loss: "Stop-loss",
  take_profit: "Take-profit",
};

/** The simulated time has no time zone: it is shown as it is. */
export const marketMoment = (value: string) => `${formatDate(value)}, ${value.slice(11, 16)}`;

/** Prices of any asset class in one column. */
export const plainPrice = (value: number) =>
  value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
