import { FormMessage } from "../../lib/forms";
import { Empty, Loading } from "../../lib/ui";
import { usePortfolioChange, usePortfolioData } from "../portfolio/api";
import { formatQuantity } from "../portfolio/format";
import { marketMoment, plainPrice, TYPES, type Order } from "./api";

const STATUS = {
  pending: { label: "Waiting", tone: "badge" },
  filled: { label: "Done", tone: "badge badge-good" },
  rejected: { label: "Refused", tone: "badge badge-bad" },
  cancelled: { label: "Cancelled", tone: "badge" },
};

export function Orders({ id, marketTime, limit = 20 }: { id: number; marketTime: string; limit?: number }) {
  const { data, error, isPending } = usePortfolioData<Order[]>(id, `/orders?limit=${limit}`, marketTime);
  const cancel = usePortfolioChange();
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  if (data.length === 0) return <Empty title="No orders yet">Every order you send appears here, with its state and its risk check.</Empty>;
  return (
    <>
      <FormMessage error={cancel.error ?? error} />
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Market time</th>
              <th scope="col">Order</th>
              <th scope="col">Type</th>
              <th scope="col">State</th>
              <th scope="col">Risk check</th>
            </tr>
          </thead>
          <tbody>
            {data.map((order) => (
              <tr key={order.id}>
                <td className="nowrap">{marketMoment(order.market_time)}</td>
                <td className="nowrap">
                  {order.side === "buy" ? "Buy" : "Sell"} {formatQuantity(order.quantity)} {order.symbol}
                </td>
                <td>{TYPES[order.order_type]}{order.trigger_price !== null && ` ${plainPrice(order.trigger_price)}`}</td>
                <td className="nowrap">
                  <span className={STATUS[order.status].tone}>{STATUS[order.status].label}</span>{" "}
                  {order.status === "pending" && (
                    <button
                      type="button"
                      className="secondary"
                      disabled={cancel.isPending}
                      onClick={() => cancel.mutate({ path: `/${id}/orders/${order.id}/cancel`, method: "POST" })}
                    >
                      Cancel
                    </button>
                  )}
                </td>
                <td>{order.reasons.join(" ") || "Within the limits"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
