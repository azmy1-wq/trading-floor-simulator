import { useState } from "react";
import { Link } from "react-router";
import { ApiError } from "../../lib/api";
import { Field, FormMessage } from "../../lib/forms";
import { Dialog, Segments } from "../../lib/ui";
import type { Quote } from "../market/api";
import { formatPrice } from "../market/format";
import { usePortfolioChange, type Portfolio } from "../portfolio/api";
import { formatQuantity, money } from "../portfolio/format";
import { report } from "../guide/signals";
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

/** For the guide, which explains a failure in simple words. */
function problemOf(error: Error): "closed" | "offline" | "refused" {
  const status = error instanceof ApiError ? error.status : 0;
  if (status === 0 || status >= 500) return "offline";
  return status === 409 ? "closed" : "refused";
}

const TYPES = [{ id: "market", label: "Market" }, { id: "limit", label: "Limit" }] as const;

const isAmount = (value: string) => Number(value) > 0 && /^\d*\.?\d{0,4}$/.test(value.trim());

/** Prepares an order. Nothing is sent before the confirmation window. */
export function OrderTicket({ quote, portfolio, firstSide = "buy" }: { quote: Quote; portfolio: Portfolio; firstSide?: Side }) {
  const [side, setSide] = useState<Side>(firstSide);
  const [type, setType] = useState<"market" | "limit">("market");
  const [quantity, setQuantity] = useState("");
  const [limit, setLimit] = useState("");
  const [errors, setErrors] = useState<{ quantity?: string; limit?: string }>({});
  // The key makes a repeated confirmation count once.
  const [draft, setDraft] = useState<(Draft & { idempotency_key: string }) | null>(null);
  const preview = usePortfolioChange<Preview>();
  const send = usePortfolioChange<Order>();

  const held = portfolio.open_positions.find(({ symbol }) => symbol === quote.symbol)?.quantity ?? 0;
  const price = type === "limit" && Number(limit) > 0 ? Number(limit) : quote.price;
  const estimate = Number(quantity) > 0 ? Number(quantity) * price : 0;
  const available = side === "buy" ? portfolio.cash : held;
  const edit = () => {
    setErrors({});
    preview.reset();
    send.reset();
  };
  const fill = (share: number) => {
    edit();
    // Two percent stay free for the costs and the movement of the price.
    const most = side === "sell" ? held : (portfolio.cash * 0.98) / price;
    const amount = Math.floor(most * share * 10_000) / 10_000;
    setQuantity(String(side === "buy" && quote.asset_class === "stock" ? Math.floor(amount) : amount));
  };

  const review = () => {
    const found = {
      quantity: isAmount(quantity) ? undefined : "Enter a quantity above 0, with 4 decimals at most.",
      limit: type === "limit" && !(Number(limit) > 0) ? "Enter the price you want." : undefined,
    };
    setErrors(found);
    if (found.quantity || found.limit) return;
    const body: Draft = {
      symbol: quote.symbol, side, order_type: type, quantity: quantity.trim(), limit_price: type === "limit" ? limit : null,
    };
    send.reset();
    preview.mutate(
      { path: `/${portfolio.id}/orders/preview`, method: "POST", body },
      {
        onSuccess: ({ decision }) => {
          setDraft({ ...body, idempotency_key: crypto.randomUUID() });
          report("order", { side, status: decision === "reject" ? "refused" : "checked" });
        },
        onError: (error) => report("order", { side, status: problemOf(error) }),
      },
    );
  };

  const verb = side === "buy" ? "Buy" : "Sell";
  return (
    <>
      <form
        className="ticket" noValidate
        data-guide="ticket" data-symbol={quote.symbol} data-price={quote.price} data-cash={portfolio.cash} data-held={held} data-purpose={portfolio.purpose}
        onSubmit={(event) => {
          event.preventDefault();
          review();
        }}
      >
        <div className="sides" role="group" aria-label="Operation">
          {(["buy", "sell"] as const).map((value) => (
            <button
              key={value} type="button" data-guide={`side-${value}`} className={value} aria-pressed={side === value}
              onClick={() => {
                edit();
                setSide(value);
              }}
            >
              {value === "buy" ? "Buy" : "Sell"}
            </button>
          ))}
        </div>
        <div className="field order-type">
          <Segments
            label="Order type" guide="type" value={type} options={TYPES}
            onChange={(value) => {
              edit();
              setType(value);
            }}
          />
          <small>{type === "market" ? "Carried out now, at the current price." : "Waits until the market reaches your price."}</small>
        </div>
        <div>
          <Field
            label="Quantity" data-guide="quantity" name="quantity" type="number" min="0.0001" step="any" inputMode="decimal" value={quantity} error={errors.quantity}
            hint={`In units of 1 ${quote.unit}`}
            onChange={(event) => {
              edit();
              setQuantity(event.target.value);
            }}
          />
          <div className="quick" role="group" aria-label={side === "buy" ? "Part of your cash" : "Part of your position"}>
            {[0.1, 0.25, 0.5, 1].map((share) => (
              <button key={share} type="button" data-guide={`part-${share * 100}`} className="secondary" disabled={available <= 0} onClick={() => fill(share)}>
                {share === 1 ? "Max" : `${share * 100}%`}
              </button>
            ))}
          </div>
        </div>
        {type === "limit" && (
          <Field
            label={side === "buy" ? "Highest price" : "Lowest price"} name="limit_price" type="number" min="0" step="any"
            inputMode="decimal" value={limit} error={errors.limit} hint={`Current price: ${formatPrice(quote.price, quote.asset_class)}`}
            onChange={(event) => {
              edit();
              setLimit(event.target.value);
            }}
          />
        )}
        <dl className="lines">
          <div><dt>Available cash</dt><dd>{money(portfolio.cash)}</dd></div>
          <div><dt>You hold</dt><dd>{formatQuantity(held)} {quote.symbol}</dd></div>
          <div className="total"><dt>Estimated value</dt><dd>{money(estimate)}</dd></div>
        </dl>
        <FormMessage error={preview.error} {...(send.data && outcome(send.data))} />
        <button type="submit" data-guide="review" className={`large ${side}`} disabled={preview.isPending}>
          {preview.isPending ? "Checking…" : `Review: ${verb.toLowerCase()} ${quote.symbol}`}
        </button>
        <p className="muted message">Simulated order with virtual money. No real trade takes place.</p>
        {send.data?.status === "filled" && <Link to="/portfolio">See the updated portfolio</Link>}
      </form>
      {draft && preview.data && (
        <Confirmation
          quote={quote} draft={draft} plan={preview.data} error={send.error} isSending={send.isPending}
          onClose={() => {
            setDraft(null);
            send.reset();
          }}
          onConfirm={() =>
            send.mutate({ path: `/${portfolio.id}/orders`, method: "POST", body: draft }, {
              onSuccess: ({ status }) => {
                setDraft(null);
                if (status !== "rejected") setQuantity("");
                report("order", { side: draft.side, status: status === "rejected" ? "refused" : status });
              },
              onError: (failure) => report("order", { side: draft.side, status: problemOf(failure) }),
            })
          }
        />
      )}
    </>
  );
}

function Confirmation({ quote, draft, plan, error, isSending, onClose, onConfirm }: {
  quote: Quote;
  draft: Draft;
  plan: Preview;
  error: Error | null;
  isSending: boolean;
  onClose: () => void;
  onConfirm: () => void;
}) {
  const verb = draft.side === "buy" ? "Buy" : "Sell";
  return (
    <Dialog title={`${verb} ${formatQuantity(Number(draft.quantity))} ${quote.symbol}`} onClose={onClose}>
      <p className="message"><span data-guide="order-verdict" className={VERDICT[plan.decision].tone}>{VERDICT[plan.decision].label}</span></p>
      {plan.reasons.length > 0 && <ul>{plan.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
      <dl className="lines spaced">
        <div><dt>Order type</dt><dd>{draft.order_type === "limit" ? "Limit" : "Market"}</dd></div>
        <div>
          <dt>{plan.waiting ? "Your price" : "Price with spread and slippage"}</dt>
          <dd>{formatPrice(plan.price, quote.asset_class)}</dd>
        </div>
        {plan.accrued_interest > 0 && <div><dt>Accrued interest</dt><dd>{money(plan.accrued_interest)}</dd></div>}
        <div data-guide="order-amount"><dt>Amount</dt><dd>{money(plan.amount)}</dd></div>
        <div data-guide="order-fees"><dt>Commission</dt><dd>{money(plan.fees)}</dd></div>
        <div className="total"><dt>Cash after the order</dt><dd>{money(plan.cash_after)}</dd></div>
      </dl>
      <p className="muted">
        {plan.decision === "reject"
          ? "Nothing was sent and your cash is unchanged."
          : plan.waiting
          ? "The market has not reached your price. The order waits, and the risk is checked again when it is carried out."
          : "The market moves: the final price is the one at the moment you confirm."}{" "}
        {plan.decision !== "reject" && "This is a simulated trade."}
      </p>
      <FormMessage error={error} />
      <div className="actions">
        <button type="button" className="secondary" data-guide="order-cancel" onClick={onClose}>{plan.decision === "reject" ? "Change the order" : "Cancel"}</button>
        {plan.decision !== "reject" && (
          <button type="button" data-guide="order-confirm" className={draft.side} disabled={isSending} onClick={onConfirm}>
            {isSending ? "Sending…" : `Confirm the ${draft.side === "buy" ? "purchase" : "sale"}`}
          </button>
        )}
      </div>
    </Dialog>
  );
}
