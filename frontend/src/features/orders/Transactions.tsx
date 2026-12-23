import { useState } from "react";
import { Field, FormMessage, text } from "../../lib/forms";
import { Empty, Loading } from "../../lib/ui";
import { usePortfolioData } from "../portfolio/api";
import { formatQuantity, Gain, money } from "../portfolio/format";
import { marketMoment, plainPrice, TYPES, type TransactionPage } from "./api";

const PAGE = 25;

export function Transactions({ id, marketTime }: { id: number; marketTime: string }) {
  const [filters, setFilters] = useState("");
  const [offset, setOffset] = useState(0);
  const path = `/transactions?limit=${PAGE}&offset=${offset}${filters}`;
  const { data, error, isPending } = usePortfolioData<TransactionPage>(id, path, marketTime);
  const change = (next: string) => {
    setFilters(next);
    setOffset(0);
  };
  return (
    <>
      <form
        className="inline"
        onReset={() => change("")}
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const chosen = ["symbol", "side", "start", "end"].filter((name) => text(form, name).trim());
          change(chosen.map((name) => `&${name}=${encodeURIComponent(text(form, name).trim())}`).join(""));
        }}
      >
        <Field label="Symbol" name="symbol" size={10} />
        <label className="field">
          <span>Operation</span>
          <select name="side" defaultValue="">
            <option value="">All</option>
            <option value="buy">Buy</option>
            <option value="sell">Sell</option>
          </select>
        </label>
        <Field label="From (market date)" name="start" type="date" />
        <Field label="To" name="end" type="date" />
        <button type="submit">Filter</button>
        <button type="reset" className="secondary" disabled={!filters}>Clear</button>
      </form>
      <FormMessage error={error} />
      {isPending && <Loading />}
      {data && (
        <>
          {data.total === 0
            ? <Empty title="No transaction">{filters ? "Nothing matches these filters." : "Executed orders appear here."}</Empty>
            : <p className="muted">{data.total === 1 ? "1 transaction" : `${data.total} transactions`}{filters && " found with these filters"}</p>}
          {data.items.length > 0 && (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Market time</th>
                    <th scope="col">Operation</th>
                    <th scope="col">Order type</th>
                    <th scope="col" className="number">Price</th>
                    <th scope="col" className="number">Amount</th>
                    <th scope="col" className="number">Fees</th>
                    <th scope="col" className="number">Profit made</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((item) => (
                    <tr key={item.id}>
                      <td className="nowrap">{marketMoment(item.market_time)}</td>
                      <td className="nowrap">
                        {item.side === "buy" ? "Buy" : "Sell"} {formatQuantity(item.quantity)} {item.symbol}
                      </td>
                      <td>{TYPES[item.order_type]}</td>
                      <td className="number">{plainPrice(item.price)}</td>
                      <td className="number">{money(item.amount)}</td>
                      <td className="number">{money(item.fees)}</td>
                      <td className="number">{item.realised_pnl === null ? "" : <Gain value={item.realised_pnl} />}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {data.total > PAGE && (
            <div className="actions">
              <button type="button" className="secondary" disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>
                Newer
              </button>
              <button
                type="button" className="secondary" disabled={offset + PAGE >= data.total}
                onClick={() => setOffset(offset + PAGE)}
              >
                Older
              </button>
            </div>
          )}
        </>
      )}
    </>
  );
}
