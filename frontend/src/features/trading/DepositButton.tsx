import { Wallet } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { Dialog, Empty, Failure, Loading } from "../../lib/ui";
import { usePortfolioChange, usePortfolios } from "../portfolio/api";
import { money } from "../portfolio/format";

const AMOUNTS = [1_000, 5_000, 10_000, 25_000];

function DepositForm({ onClose }: { onClose: () => void }) {
  const { data, error, isPending, refetch } = usePortfolios();
  const deposit = usePortfolioChange();
  const [amount, setAmount] = useState("5000");
  const [done, setDone] = useState("");
  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  // Exercises, challenges and the agent keep the capital they started with.
  const own = data.filter(({ purpose }) => purpose === "personal");
  if (own.length === 0) {
    return <Empty title="Open a portfolio first" action={<Link className="button" to="/portfolio" onClick={onClose}>Open a portfolio</Link>}>Virtual money goes into one of your portfolios.</Empty>;
  }
  const stored = localStorage.getItem("portfolio");
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const id = text(new FormData(event.currentTarget), "portfolio");
        const name = own.find((item) => String(item.id) === id)?.name ?? "";
        deposit.mutate({ path: `/${id}/deposits`, method: "POST", body: { amount: Number(amount) } }, {
          onSuccess: () => setDone(`${money(Number(amount))} of virtual money added to ${name}.`),
        });
      }}
    >
      <label className="field">
        <span>Portfolio</span>
        <select name="portfolio" defaultValue={own.some(({ id }) => String(id) === stored) ? stored ?? undefined : undefined}>
          {own.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </select>
      </label>
      <div>
        <Field label="Amount (USD)" name="amount" type="number" min="1" step="0.01" required value={amount} onChange={(event) => setAmount(event.target.value)} />
        <div className="quick" role="group" aria-label="Usual amounts">
          {AMOUNTS.map((value) => <button key={value} type="button" className="secondary" onClick={() => setAmount(String(value))}>{money(value).replace(".00", "")}</button>)}
        </div>
      </div>
      <p className="muted message">Virtual money only: no bank account is involved. A deposit is not counted as a gain.</p>
      <FormMessage error={deposit.error} success={deposit.isSuccess && done} />
      <div className="actions">
        <button type="button" className="secondary" onClick={onClose}>Close</button>
        <button type="submit" disabled={deposit.isPending}>Add virtual money</button>
      </div>
    </form>
  );
}

/** Call to action of the header. */
export function DepositButton() {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <button type="button" className="deposit" aria-label="Deposit" onClick={() => setIsOpen(true)}><Wallet size={16} aria-hidden="true" /> <span>Deposit</span></button>
      {isOpen && <Dialog title="Deposit virtual money" onClose={() => setIsOpen(false)}><DepositForm onClose={() => setIsOpen(false)} /></Dialog>}
    </>
  );
}
