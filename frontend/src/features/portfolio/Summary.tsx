import { Stats } from "../../lib/ui";
import type { Portfolio } from "./api";
import { Gain, money, percent } from "./format";

export function Summary({ portfolio }: { portfolio: Portfolio }) {
  const invested = portfolio.total_value - portfolio.cash - portfolio.unrealised_pnl;
  return (
    <Stats
      items={[
        {
          label: "Total value", main: true, guide: "total-value", value: <span data-testid="total">{money(portfolio.total_value)}</span>,
          note: <>Today <Gain value={portfolio.day_pnl} /></>,
        },
        { label: "Available cash", guide: "available-cash", value: money(portfolio.cash), note: percent(portfolio.cash / portfolio.total_value) },
        { label: "Invested capital", value: money(invested), note: "At cost, fees included" },
        { label: "Unrealized P/L", value: <Gain value={portfolio.unrealised_pnl} />, note: "On open positions" },
        { label: "Realized P/L", value: <Gain value={portfolio.realised_pnl} />, note: "On sales and coupons" },
        { label: "Total return", value: percent(portfolio.total_return, 2), note: <Gain value={portfolio.total_pnl} /> },
      ]}
    />
  );
}
