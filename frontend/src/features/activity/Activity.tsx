import { ArrowDownLeft, ArrowUpRight, Ban, Coins, PiggyBank, Wallet } from "lucide-react";
import { Empty, Failure, Loading } from "../../lib/ui";
import { marketMoment, plainPrice, TYPES } from "../orders/api";
import { formatQuantity, Gain, money } from "../portfolio/format";
import { useActivity, type ActivityEvent } from "./api";

const AUTHORS = { user: "", agent: " by the agent", system: "" };

function describe(event: ActivityEvent): string {
  const what = `${formatQuantity(event.quantity ?? 0)} ${event.symbol ?? ""}`;
  if (event.kind === "opened") return `Portfolio opened: ${event.portfolio}`;
  if (event.kind === "deposit") return `Virtual deposit in ${event.portfolio}`;
  if (event.kind === "coupon") return `Coupon received from ${event.symbol ?? "a bond"}`;
  if (event.kind === "refused") return `Refused: ${event.side === "buy" ? "buy" : "sell"} ${what}`;
  return `${event.side === "buy" ? "Bought" : "Sold"} ${what} at ${plainPrice(event.price ?? 0)}${AUTHORS[event.origin ?? "user"]}`;
}

export function EventLine({ event }: { event: ActivityEvent }) {
  const Icon = { opened: Wallet, deposit: PiggyBank, coupon: Coins, refused: Ban, trade: event.side === "buy" ? ArrowDownLeft : ArrowUpRight }[event.kind];
  const automatic = event.order_type === "stop_loss" || event.order_type === "take_profit";
  return (
    <li>
      <Icon size={16} aria-hidden="true" className={event.is_new ? "new" : undefined} />
      <p>{describe(event)}</p>
      <span className="number">
        {event.realised_pnl !== null ? <Gain value={event.realised_pnl} /> : event.amount !== null && money(event.amount)}
      </span>
      <small>
        {marketMoment(event.market_time)}
        {event.kind !== "opened" && `, ${event.portfolio}`}
        {automatic && event.order_type && `, ${TYPES[event.order_type].toLowerCase()}`}
        {event.reasons.length > 0 && `. ${event.reasons.join(" ")}`}
      </small>
    </li>
  );
}

export function RecentActivity({ portfolioId, limit = 8 }: { portfolioId: number; limit?: number }) {
  const { data, error, isPending, refetch } = useActivity(limit, portfolioId);
  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  if (data.events.length === 0) return <Empty title="Nothing yet">Your orders and coupons appear here.</Empty>;
  return <ul className="events">{data.events.map((event) => <EventLine key={event.id} event={event} />)}</ul>;
}
