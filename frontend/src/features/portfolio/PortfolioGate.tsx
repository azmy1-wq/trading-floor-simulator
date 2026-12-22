import { useState, type ReactNode } from "react";
import { FormMessage, Field, text } from "../../lib/forms";
import { useMarket, type Market } from "../market/api";
import { ClockBanner } from "../market/format";
import { usePortfolioChange, usePortfolios, type PortfolioSummary } from "./api";

const STORED = "portfolio";

/** The user's portfolios and the one being looked at, remembered by this browser. */
export function useCurrentPortfolio() {
  const list = usePortfolios();
  const [chosen, setChosen] = useState(() => Number(localStorage.getItem(STORED)));
  const select = (id: number) => {
    localStorage.setItem(STORED, String(id));
    setChosen(id);
  };
  const current = list.data?.find(({ id }) => id === chosen) ?? list.data?.[0];
  return { list, current, select };
}

export function PortfolioPicker({ list, current, onSelect }: {
  list: PortfolioSummary[];
  current: PortfolioSummary;
  onSelect: (id: number) => void;
}) {
  return (
    <label className="picker">
      Portfolio{" "}
      <select value={current.id} onChange={(event) => onSelect(Number(event.target.value))}>
        {list.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
      </select>
    </label>
  );
}

export function CreatePortfolio({ onCreated }: { onCreated: (id: number) => void }) {
  const create = usePortfolioChange<PortfolioSummary>();
  return (
    <form
      className="inline"
      onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const body = { name: text(new FormData(form), "name") };
        create.mutate({ path: "", method: "POST", body }, {
          onSuccess: ({ id }) => {
            form.reset();
            onCreated(id);
          },
        });
      }}
    >
      <Field label="Name of the new portfolio" name="name" required maxLength={100} />
      <button type="submit" disabled={create.isPending}>Create portfolio</button>
      <FormMessage error={create.error} />
    </form>
  );
}

interface Props {
  title: string;
  children: (portfolio: PortfolioSummary, market: Market, marketTime: string, select: (id: number) => void) => ReactNode;
}

/** Shows a screen about one portfolio, once there is a market and a portfolio. */
export function PortfolioGate({ title, children }: Props) {
  const market = useMarket();
  const { list, current, select } = useCurrentPortfolio();

  if (market.isPending || list.isPending) return <p role="status">Loading…</p>;
  const clock = market.data?.clock;
  return (
    <section>
      <h1>{title}</h1>
      <FormMessage error={market.error ?? list.error} />
      {market.data && !clock && (
        <p role="status">The first data import is in progress. It takes one to three minutes, then trading opens.</p>
      )}
      {clock && <ClockBanner clock={clock} />}
      {clock && list.data && !current && (
        <>
          <h2>Open your first portfolio</h2>
          <p>
            You receive virtual money to buy shares, bonds, commodities and currencies at simulated
            market prices. No real money is involved.
          </p>
          <CreatePortfolio onCreated={select} />
        </>
      )}
      {market.data && clock && list.data && current && (
        <>
          {list.data.length > 1 && <PortfolioPicker list={list.data} current={current} onSelect={select} />}
          {children(current, market.data, clock.market_time, select)}
        </>
      )}
    </section>
  );
}
