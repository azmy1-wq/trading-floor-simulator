import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { Change, formatDate } from "../market/format";
import { useAnomalies } from "./api";

const times = (value: number) => `${value.toFixed(1)} times`;

/** Days that differ strongly from the 60 days before them. */
export function Anomalies({ marketDate, days, symbol }: { marketDate: string | undefined; days: number; symbol?: string }) {
  const { data, error, isPending } = useAnomalies(marketDate, days, symbol);
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  if (data.length === 0) return <p>No unusual day in this period.</p>;
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Day</th>
              {!symbol && <th scope="col">Asset</th>}
              <th scope="col" className="number">Change</th>
              <th scope="col" className="number">Size of the move</th>
              <th scope="col" className="number">Low to high</th>
              <th scope="col" className="number">Volume</th>
            </tr>
          </thead>
          <tbody>
            {data.map((item) => (
              <tr key={`${item.symbol} ${item.date}`}>
                <th scope="row" className="nowrap">{formatDate(item.date)}</th>
                {!symbol && <td><Link to={`/market/${item.symbol}`}>{item.name}</Link></td>}
                <td className="number"><Change value={item.daily_return * 100} /></td>
                <td className="number">{times(item.move)}</td>
                <td className="number">{item.range <= 1 ? "usual" : times(item.range)}</td>
                <td className="number">{item.volume <= 1 ? "usual" : times(item.volume)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">Volume is “usual” too when it is not published, for example for currencies.</p>
    </>
  );
}
