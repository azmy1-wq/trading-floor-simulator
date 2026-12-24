import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { Empty } from "../../lib/ui";
import { formatDate, formatPrice } from "../market/format";
import { usePortfolioChange, type Portfolio, type Position } from "./api";
import { formatQuantity, Gain, money, percent } from "./format";

function Protection({ portfolioId, position, onDone }: { portfolioId: number; position: Position; onDone: () => void }) {
  const change = usePortfolioChange();
  return (
    <form
      className="inline"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const body = { stop_loss: text(form, "stop_loss") || null, take_profit: text(form, "take_profit") || null };
        change.mutate(
          { path: `/${portfolioId}/positions/${position.id}/protection`, method: "PUT", body },
          { onSuccess: onDone },
        );
      }}
    >
      <Field
        label="Stop-loss: sell if the price falls to" name="stop_loss" type="number" step="any" min="0"
        defaultValue={position.stop_loss ?? ""}
      />
      <Field
        label="Take-profit: sell if the price rises to" name="take_profit" type="number" step="any" min="0"
        defaultValue={position.take_profit ?? ""}
      />
      <button type="submit" disabled={change.isPending}>Save</button>
      <button type="button" className="secondary" onClick={onDone}>Close</button>
      <FormMessage error={change.error} />
    </form>
  );
}

export function OpenPositions({ portfolio, editable = false }: { portfolio: Portfolio; editable?: boolean }) {
  const [edited, setEdited] = useState<number | null>(null);
  if (portfolio.open_positions.length === 0) {
    return (
      <Empty title="No open position" action={<Link className="button secondary" to="/market">Explore the markets</Link>}>
        Buy an asset with your virtual cash, and it appears here.
      </Empty>
    );
  }
  const position = portfolio.open_positions.find(({ id }) => id === edited);
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Asset</th>
              <th scope="col" className="number">Quantity</th>
              {editable && <th scope="col" className="number">Average cost</th>}
              <th scope="col" className="number">Price</th>
              <th scope="col" className="number">Value</th>
              <th scope="col" className="number">Share</th>
              <th scope="col" className="number">Profit or loss</th>
              {editable && <th scope="col" className="number">Stop-loss</th>}
              {editable && <th scope="col" className="number">Take-profit</th>}
              {editable && <th scope="col">Automatic sale</th>}
            </tr>
          </thead>
          <tbody>
            {portfolio.open_positions.map((item) => {
              const price = (value: number | null) => (value === null ? "None" : formatPrice(value, item.asset_class));
              return (
                <tr key={item.id} data-guide={`position:${item.symbol}`}>
                  <th scope="row"><span className="asset-name"><Link to={`/market/${item.symbol}`}>{item.symbol}</Link><small>{item.name}</small></span></th>
                  <td className="number">{formatQuantity(item.quantity)}</td>
                  {editable && <td className="number">{price(item.average_cost)}</td>}
                  <td className="number">{price(item.price)}</td>
                  <td className="number">
                    {money(item.value)}
                    {item.accrued_interest > 0 && <small className="muted">incl. {money(item.accrued_interest)} interest</small>}
                  </td>
                  <td className="number">{percent(item.value / portfolio.total_value)}</td>
                  <td className="number" data-guide={`gain:${item.symbol}`}><Gain value={item.unrealised_pnl} /></td>
                  {editable && <td className="number">{price(item.stop_loss)}</td>}
                  {editable && <td className="number">{price(item.take_profit)}</td>}
                  {editable && (
                    <td>
                      <button
                        type="button" className="secondary" aria-label={`Automatic sale of ${item.symbol}`}
                        onClick={() => setEdited(item.id)}
                      >
                        Set
                      </button>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {portfolio.open_positions.some(({ accrued_interest: interest }) => interest > 0) && (
        <p className="muted">
          Bonds: the price leaves out the interest earned since the last coupon, as on real markets. The value and the
          average cost include it.
        </p>
      )}
      {editable && position && (
        <div className="card spaced">
          <h3>Automatic sale of {position.symbol}</h3>
          <p className="muted">
            Leave a field empty to remove it. The sale happens at the next market update, at the price of that
            moment. After a sharp fall, it can be worse than your stop-loss.
          </p>
          <Protection key={position.id} portfolioId={portfolio.id} position={position} onDone={() => setEdited(null)} />
        </div>
      )}
    </>
  );
}

export function ClosedPositions({ positions }: { positions: Position[] }) {
  if (positions.length === 0) return <Empty title="No closed position">A position moves here once everything is sold.</Empty>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Asset</th>
            <th scope="col">Opened</th>
            <th scope="col">Closed</th>
            <th scope="col" className="number">Final profit or loss</th>
          </tr>
        </thead>
        <tbody>
          {positions.map((item) => (
            <tr key={item.id}>
              <th scope="row"><Link to={`/market/${item.symbol}`}>{item.symbol}</Link></th>
              <td>{formatDate(item.opened_at)}</td>
              <td>{item.closed_at && formatDate(item.closed_at)}</td>
              <td className="number"><Gain value={item.realised_pnl} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
