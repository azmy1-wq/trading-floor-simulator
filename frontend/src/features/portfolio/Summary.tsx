import type { Portfolio } from "./api";
import { Gain, money, percent } from "./format";

export function Summary({ portfolio }: { portfolio: Portfolio }) {
  return (
    <>
      <p className="quote">
        <strong data-testid="total">{money(portfolio.total_value)}</strong>{" "}
        <Gain value={portfolio.total_pnl} /> ({percent(portfolio.total_return, 2)}) since the start
      </p>
      <dl className="facts">
        <div><dt>Today</dt><dd><Gain value={portfolio.day_pnl} /></dd></div>
        <div><dt>Cash</dt><dd>{money(portfolio.cash)}</dd></div>
        <div><dt>Profit on open positions</dt><dd><Gain value={portfolio.unrealised_pnl} /></dd></div>
        <div><dt>Profit already made</dt><dd><Gain value={portfolio.realised_pnl} /></dd></div>
      </dl>
    </>
  );
}
