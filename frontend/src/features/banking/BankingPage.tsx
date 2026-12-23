import type { ReactNode } from "react";
import { Link } from "react-router";
import { About, Empty, Failure, Loading, Page, Panel } from "../../lib/ui";
import { Source } from "../market/format";
import { percent } from "../portfolio/format";
import { BankTable } from "../stress/BankTable";
import { useOverview, type Bank, type Category } from "../stress/api";

const KINDS: Record<Category, { title: string; description: string; other: Category; about: { title: string; text: string }[] }> = {
  conventional: {
    title: "Conventional banking", description: "Banks that lend at interest and owe their deposits whatever happens.",
    other: "non_conventional",
    about: [
      { title: "How it earns", text: "The gap between the interest it receives on loans and the interest it pays on deposits." },
      { title: "Who bears a loss", text: "The bank alone: its profit first, then its capital. Depositors lose nothing in this model." },
      { title: "When rates rise", text: "Most loans follow the market, but so do many deposits. The gap can shrink." },
      { title: "Main risks", text: "Borrowers who do not repay, a rise in the cost of deposits, and the fall of the bonds it holds." },
    ],
  },
  non_conventional: {
    title: "Islamic banking", description: "Banks without interest: sales with a margin, leases and partnerships. The specification calls them non-conventional.",
    other: "conventional",
    about: [
      { title: "How it earns", text: "A margin on what it sells or leases to its clients, and a part of the profits of its partnerships." },
      { title: "Who bears a loss", text: "Investment accounts share profits and losses. To keep these clients, the bank takes a part of their losses." },
      { title: "When rates rise", text: "Sales keep the price that was agreed, so income follows the market slowly." },
      { title: "Main risks", text: "Clients who do not pay, depositors who leave for a better return, and losses in partnerships." },
    ],
  },
};

/** Shares of the financing, as published by the banks. */
const CONTRACTS: Record<string, string> = {
  sale: "Sale with a margin (murabaha)",
  lease: "Lease (ijara)",
  agency: "Investment agency (wakala)",
  partnership: "Partnership (mudaraba, musharaka)",
  other: "Other financing",
};

const billions = (value: number | undefined) =>
  `${((value ?? 0) / 1000).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} billion TND`;

function Line({ label, estimated = false, children }: { label: string; estimated?: boolean; children: ReactNode }) {
  return <div><dt>{label}</dt><dd>{children}{estimated && " *"}</dd></div>;
}

function BankCard({ bank }: { bank: Bank }) {
  const { figures: { total_assets: assets, total_capital: capital = 0, risk_weighted_assets: weighted = 0, npl_ratio: npl = 0, ...rest } } = bank;
  const mix = Object.entries(bank.financing_mix).toSorted(([, a], [, b]) => b - a);
  return (
    <Panel
      title={bank.name}
      actions={bank.is_synthetic ? <Source value="simulated" /> : <span className="muted">Accounts of {bank.fiscal_year}</span>}
    >
      <dl className="lines">
        <Line label="Total assets">{billions(assets)}</Line>
        <Line label="Loans and financing">{billions(rest.gross_financing)}</Line>
        <Line label="Bad loan ratio">{percent(npl)}</Line>
        <Line
          label="Total capital ratio"
          estimated={bank.estimated.includes("total_capital") || bank.estimated.includes("risk_weighted_assets")}
        >
          {weighted > 0 ? percent(capital / weighted) : "n/a"}
        </Line>
        <Line label="Yearly profit">{(rest.net_income ?? 0).toLocaleString("en-US", { maximumFractionDigits: 0 })} million TND</Line>
        {bank.category === "non_conventional" && (
          <Line label="Deposits that share profits and losses">
            {rest.deposits ? percent((rest.investment_accounts ?? 0) / rest.deposits, 0) : "n/a"}
          </Line>
        )}
      </dl>
      {mix.length > 0 && (
        <>
          <h3>What it finances</h3>
          {mix.map(([name, part]) => (
            <div key={name} className="exposure">
              <span>{CONTRACTS[name] ?? name}</span>
              <span className="number">{percent(part, 0)}</span>
              <span className="bar" aria-hidden="true"><span style={{ width: `${part * 100}%` }} /></span>
            </div>
          ))}
        </>
      )}
    </Panel>
  );
}

/** One kind of bank: how it works, and the banks of this kind that the stress tests know. */
export function BankingPage({ category }: { category: Category }) {
  const { title, description, about, other } = KINDS[category];
  const { data, error, isPending, refetch } = useOverview();
  const banks = data?.banks.filter((bank) => bank.category === category) ?? [];
  return (
    <Page title={title} description={description} actions={<Link className="button" to="/stress">Test these banks</Link>}>
      <About items={about} />
      <p className="notice">A student exercise on public figures and estimates. It says nothing about the real soundness of a bank.</p>
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && banks.length === 0 && <Empty title="No bank of this kind yet" />}
      {banks.length > 0 && (
        <>
          <div className="cards panels">{banks.map((bank) => <BankCard key={bank.id} bank={bank} />)}</div>
          <p className="muted">* Calculated from at least one estimated figure.</p>
          <BankTable banks={banks} />
          <p>
            Compare with <Link to={other === "conventional" ? "/banking/conventional" : "/banking/islamic"}>{other === "conventional" ? "conventional" : "Islamic"} banking</Link>,
            or see what separates the two in a <Link to="/stress">stress test</Link>.
          </p>
        </>
      )}
    </Page>
  );
}
