import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import type { Quote } from "../market/api";
import { formatPrice } from "../market/format";
import { usePortfolioChange, usePortfolioData, type Portfolio, type PortfolioSummary } from "../portfolio/api";
import { formatQuantity, money } from "../portfolio/format";
import { PortfolioPicker, useCurrentPortfolio } from "../portfolio/PortfolioGate";
import type { Order, OrderType, Preview, Side } from "./api";

interface Draft {
  symbol: string;
  side: Side;
  order_type: OrderType;
  quantity: string;
  limit_price: string | null;
}

const VERDICT = {
  accept: { label: "Accepted by the risk check", tone: "badge badge-good" },
  warn: { label: "Accepted, close to a limit", tone: "badge badge-warn" },
  reject: { label: "Refused by the risk check", tone: "badge badge-bad" },
};

function outcome({ status, reasons, side, quantity, symbol }: Order) {
  const what = `${formatQuantity(quantity)} ${symbol}`;
  if (status === "filled") return { success: `Done: ${side === "buy" ? "bought" : "sold"} ${what}.` };
  if (status === "pending") return { success: `Order recorded: ${what}. It waits for your price.` };
  return { error: new Error(`Order refused. ${reasons.join(" ")}`) };
}

function Ticket({ quote, portfolio, marketTime }: { quote: Quote; portfolio: PortfolioSummary; marketTime: string }) {
  const { data } = usePortfolioData<Portfolio>(portfolio.id, "", marketTime);
  const [side, setSide] = useState<Side>("buy");
  const [type, setType] = useState<OrderType>("market");
  // The key makes a repeated confirmation count once.
  const [draft, setDraft] = useState<(Draft & { idempotency_key: string }) | null>(null);
  const preview = usePortfolioChange<Preview>();
  const send = usePortfolioChange<Order>();
  const held = data?.open_positions.find(({ symbol }) => symbol === quote.symbol)?.quantity ?? 0;
  const plan = draft && preview.data;
  const edit = () => {
    setDraft(null);
    preview.reset();
    send.reset();
  };

  return (
    <>
      {data && (
        <p className="muted">
          Cash: {money(data.cash)}. You hold {formatQuantity(held)} {quote.symbol}.{" "}
          <Link to="/portfolio">Open the portfolio</Link>
        </p>
      )}
      <form
        className="inline"
        onChange={edit}
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const body: Draft = {
            symbol: quote.symbol, side, order_type: type, quantity: text(form, "quantity"),
            limit_price: type === "limit" ? text(form, "limit_price") : null,
          };
          edit();
          preview.mutate(
            { path: `/${portfolio.id}/orders/preview`, method: "POST", body },
            { onSuccess: () => setDraft({ ...body, idempotency_key: crypto.randomUUID() }) },
          );
        }}
      >
        <label className="field">
          <span>Operation</span>
          <select value={side} onChange={(event) => setSide(event.target.value as Side)}>
            <option value="buy">Buy</option>
            <option value="sell">Sell</option>
          </select>
        </label>
        <Field label="Quantity" name="quantity" type="number" min="0.0001" step="any" required />
        <label className="field">
          <span>Order type</span>
          <select value={type} onChange={(event) => setType(event.target.value as OrderType)}>
            <option value="market">At market price</option>
            <option value="limit">Only at my price (limit)</option>
          </select>
        </label>
        {type === "limit" && (
          <Field
            label={side === "buy" ? "Highest price" : "Lowest price"}
            name="limit_price" type="number" min="0" step="any" required
          />
        )}
        <button type="submit" disabled={preview.isPending}>Check the order</button>
      </form>
      <FormMessage error={preview.error ?? send.error} {...(send.data && outcome(send.data))} />
      {draft && plan && !send.data && (
        <div className="card spaced">
          <h3>
            {draft.side === "buy" ? "Buy" : "Sell"} {formatQuantity(Number(draft.quantity))} {quote.symbol}{" "}
            <span className={VERDICT[plan.decision].tone}>{VERDICT[plan.decision].label}</span>
          </h3>
          {plan.reasons.length > 0 && <ul>{plan.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
          <dl className="facts">
            <div>
              <dt>{plan.waiting ? "Your price" : "Price with spread and slippage"}</dt>
              <dd>{formatPrice(plan.price, quote.asset_class)}</dd>
            </div>
            {plan.accrued_interest > 0 && <div><dt>Accrued interest</dt><dd>{money(plan.accrued_interest)}</dd></div>}
            <div><dt>Amount</dt><dd>{money(plan.amount)}</dd></div>
            <div><dt>Commission</dt><dd>{money(plan.fees)}</dd></div>
            <div><dt>Cash after</dt><dd>{money(plan.cash_after)}</dd></div>
          </dl>
          <p className="muted">
            {plan.waiting
              ? "The market has not reached your price. The order waits, and the risk is checked again when it is carried out."
              : "The market moves: the final price is the one at the moment you confirm."}
          </p>
          <button
            type="button"
            disabled={send.isPending || plan.decision === "reject"}
            onClick={() => send.mutate({ path: `/${portfolio.id}/orders`, method: "POST", body: draft })}
          >
            Confirm the {draft.side === "buy" ? "purchase" : "sale"}
          </button>
        </div>
      )}
    </>
  );
}

export function OrderTicket({ quote, marketTime }: { quote: Quote; marketTime: string }) {
  const { list, current, select } = useCurrentPortfolio();
  return (
    <>
      <h2>Trade</h2>
      <FormMessage error={list.error} />
      {list.data && !current && <p><Link to="/dashboard">Open a portfolio</Link> to trade with virtual money.</p>}
      {list.data && current && (
        <>
          {list.data.length > 1 && <PortfolioPicker list={list.data} current={current} onSelect={select} />}
          <Ticket key={`${current.id} ${quote.symbol}`} quote={quote} portfolio={current} marketTime={marketTime} />
        </>
      )}
    </>
  );
}
