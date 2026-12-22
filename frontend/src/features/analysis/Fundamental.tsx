import { formatDate, Source } from "../market/format";
import { percent, ratio } from "../portfolio/format";
import type { Ratios } from "./api";

export function Fundamental({ ratios }: { ratios: Ratios }) {
  const plain = (value: number | null) => (value === null ? "n/a" : ratio(value));
  const share = (value: number | null) => (value === null ? "n/a" : percent(value));
  const rows: [name: string, value: string, meaning: string][] = [
    ["Price / earnings", plain(ratios.price_earnings), "Years of current profit needed to pay the share price. High: investors expect growth."],
    ["Price / book", plain(ratios.price_book), "Market value compared with the company’s own capital."],
    ["Return on equity", share(ratios.return_on_equity), "Yearly profit for 100 of own capital."],
    ["Debt / equity", plain(ratios.debt_to_equity), "Above 1, the company owes more than its own capital."],
    ["Net margin", share(ratios.net_margin), "Profit kept on 100 of sales."],
    ["Revenue growth", share(ratios.revenue_growth), "Change in sales from one year to the next."],
  ];
  return (
    <>
      <h2>Fundamental analysis</h2>
      <p className="muted">
        Accounts of the year ended {formatDate(ratios.period_end)}, with the current price. Compare companies
        of the same sector. “n/a”: a figure is missing, or negative where the ratio needs a positive one. Source:{" "}
        <Source value={ratios.source} />
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Ratio</th>
              <th scope="col" className="number">Value</th>
              <th scope="col">Meaning</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, value, meaning]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td className="number">{value}</td>
                <td className="muted">{meaning}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
