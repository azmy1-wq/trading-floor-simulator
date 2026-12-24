import { useState, type ReactNode } from "react";
import { FormMessage, Field, text } from "../../lib/forms";
import { Empty, Failure, Loading, Page } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { useMarket, type Market } from "../market/api";
import { ClockBanner } from "../market/format";
import { usePortfolioChange, usePortfolios, type PortfolioSummary } from "./api";

const STORED = "portfolio";

/** The next page about portfolios opens on this one. */
export function rememberPortfolio(id: number) {
  localStorage.setItem(STORED, String(id));
}

/** The user's portfolios and the one being looked at, remembered by this browser. */
export function useCurrentPortfolio(personal = false) {
  const list = usePortfolios();
  const [chosen, setChosen] = useState(() => Number(localStorage.getItem(STORED)));
  const select = (id: number) => {
    rememberPortfolio(id);
    setChosen(id);
  };
  const shown = personal ? list.data?.filter(({ purpose }) => purpose !== "agent") : list.data;
  const current = shown?.find(({ id }) => id === chosen) ?? shown?.[0];
  return { list, shown, current, select };
}

export function PortfolioPicker({ list, current, onSelect }: {
  list: PortfolioSummary[];
  current: PortfolioSummary;
  onSelect: (id: number) => void;
}) {
  return (
    <label className="picker">
      <span>Portfolio</span>
      <select data-guide="portfolio-picker" value={current.id} onChange={(event) => onSelect(Number(event.target.value))}>
        {list.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
      </select>
    </label>
  );
}

export function CreatePortfolio({ onCreated }: { onCreated: (id: number) => void }) {
  const create = usePortfolioChange<PortfolioSummary>();
  const { user } = useAuth();
  return (
    <form
      className="inline"
      onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const values = new FormData(form);
        const body = { name: text(values, "name"), initial_cash: text(values, "initial_cash") || null };
        create.mutate({ path: "", method: "POST", body }, {
          onSuccess: ({ id }) => {
            form.reset();
            onCreated(id);
          },
        });
      }}
    >
      <Field label="Name of the new portfolio" name="name" required maxLength={100} />
      <Field
        label="Starting cash (USD)" name="initial_cash" type="number" min="1" step="any" size={12}
        defaultValue={user?.starting_capital ?? ""} placeholder="Usual amount"
      />
      <button type="submit" data-guide="portfolio-create" disabled={create.isPending}>Create portfolio</button>
      <FormMessage error={create.error} />
    </form>
  );
}

interface Props {
  title: string;
  /** Leaves out the portfolio of the agent. */
  personal?: boolean;
  /** For pages that already show the price of an asset. */
  hideReplay?: boolean;
  /** Controls next to the title. */
  tools?: ReactNode;
  children: (portfolio: PortfolioSummary, market: Market, marketTime: string, select: (id: number) => void) => ReactNode;
}

/** Shows a screen about one portfolio, once there is a market and a portfolio. */
export function PortfolioGate({ title, personal, hideReplay, tools, children }: Props) {
  const market = useMarket();
  const { list, shown, current, select } = useCurrentPortfolio(personal);
  const clock = market.data?.clock;
  const isPending = market.isPending || list.isPending;
  return (
    <Page
      title={title}
      description={clock && !hideReplay && <ClockBanner clock={clock} />}
      actions={
        <>
          {tools}
          {shown && current && shown.length > 1 && <PortfolioPicker list={shown} current={current} onSelect={select} />}
        </>
      }
    >
      {isPending && <div className="panel"><Loading /></div>}
      {!isPending && (
        <Failure
          error={(market.data ? null : market.error) ?? (list.data ? null : list.error)}
          onRetry={() => {
            void market.refetch();
            void list.refetch();
          }}
        />
      )}
      {market.data && !clock && (
        <div className="panel" role="status">
          <Empty title="The first data import is in progress">It takes one to three minutes, then trading opens.</Empty>
        </div>
      )}
      {clock && list.data && !current && (
        <div className="panel">
          <h2>Open your first portfolio</h2>
          <p>
            You receive virtual money to buy shares, bonds, commodities and currencies at simulated
            market prices. No real money is involved.
          </p>
          <CreatePortfolio onCreated={select} />
        </div>
      )}
      {market.data && clock && current && children(current, market.data, clock.market_time, select)}
    </Page>
  );
}
