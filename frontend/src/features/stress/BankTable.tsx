import { Source } from "../market/format";
import { percent } from "../portfolio/format";
import type { Bank } from "./api";

const amount = (value: number | undefined) => (value ?? 0).toLocaleString("en-US", { maximumFractionDigits: 0 });
const FIGURES: [name: string, label: string, show: (value: number | undefined) => string][] = [
  ["total_assets", "Total assets", amount],
  ["gross_financing", "Loans and financing", amount],
  ["npl_ratio", "Bad loan ratio", (value) => percent(value ?? 0)],
  ["deposits", "Deposits", amount],
  ["investment_accounts", "Of which share profits and losses", amount],
  ["equities", "Shares held", amount],
  ["fixed_income", "Bonds held", amount],
  ["duration", "Duration of the bonds (years)", amount],
  ["total_capital", "Total capital", amount],
  ["risk_weighted_assets", "Risk-weighted assets", amount],
  ["operating_income", "Yearly income", amount],
  ["net_income", "Yearly profit", amount],
  ["floating_share", "Loans that follow interest rates", (value) => percent(value ?? 0, 0)],
];

export function BankTable({ banks }: { banks: Bank[] }) {
  return (
    <details>
      <summary>Figures of the banks and their sources</summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Millions of TND</th>
              {banks.map((bank) => (
                <th scope="col" key={bank.id} className="number">
                  {bank.name} {bank.is_synthetic && <Source value="simulated" />}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {FIGURES.map(([name, label, show]) => (
              <tr key={name}>
                <th scope="row">{label}</th>
                {banks.map((bank) => (
                  <td key={bank.id} className="number">
                    {show(bank.figures[name])}{bank.estimated.includes(name) && " *"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">* Estimated for this project: the bank does not publish this figure in the documents used.</p>
      <ul>
        {banks.map((bank) => <li key={bank.id}><strong>{bank.name}</strong>: {bank.data_source}</li>)}
      </ul>
    </details>
  );
}
