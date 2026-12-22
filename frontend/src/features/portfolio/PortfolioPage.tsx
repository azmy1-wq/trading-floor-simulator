import { useState } from "react";
import { Field, FormMessage, text } from "../../lib/forms";
import { Orders } from "../orders/Orders";
import { Transactions } from "../orders/Transactions";
import { usePortfolioChange, usePortfolioData, type Portfolio, type PortfolioSummary } from "./api";
import { Performance } from "./Performance";
import { CreatePortfolio, PortfolioGate } from "./PortfolioGate";
import { ClosedPositions, OpenPositions } from "./Positions";
import { Summary } from "./Summary";

function Manage({ portfolio, select }: { portfolio: PortfolioSummary; select: (id: number) => void }) {
  const rename = usePortfolioChange();
  const reset = usePortfolioChange<PortfolioSummary>();
  const [asked, setAsked] = useState(false);
  return (
    <details>
      <summary>Rename, reset or create a portfolio</summary>
      <form
        className="inline spaced"
        onSubmit={(event) => {
          event.preventDefault();
          const body = { name: text(new FormData(event.currentTarget), "name") };
          rename.mutate({ path: `/${portfolio.id}`, method: "PATCH", body });
        }}
      >
        <Field
          key={portfolio.name} label="Name of this portfolio" name="name" required maxLength={100}
          defaultValue={portfolio.name}
        />
        <button type="submit" disabled={rename.isPending}>Rename</button>
        <FormMessage error={rename.error} success={rename.isSuccess && "Renamed."} />
      </form>
      <div className="actions">
        {asked ? (
          <>
            <span>Your positions and history leave this portfolio, and it starts again with the starting cash. Continue?</span>
            <button
              type="button"
              disabled={reset.isPending}
              onClick={() =>
                reset.mutate({ path: `/${portfolio.id}/reset`, method: "POST" }, { onSuccess: ({ id }) => select(id) })
              }
            >
              Yes, start again
            </button>
            <button type="button" className="secondary" onClick={() => setAsked(false)}>Cancel</button>
          </>
        ) : (
          <button type="button" className="secondary" onClick={() => setAsked(true)}>Reset this portfolio</button>
        )}
        <FormMessage error={reset.error} />
      </div>
      <CreatePortfolio onCreated={select} />
    </details>
  );
}

function Content({ current, marketTime, select }: {
  current: PortfolioSummary;
  marketTime: string;
  select: (id: number) => void;
}) {
  const { data, error, isPending } = usePortfolioData<Portfolio>(current.id, "", marketTime);
  if (isPending) return <p role="status">Loading…</p>;
  if (!data) return <FormMessage error={error} />;
  return (
    <>
      <h2>{data.name}</h2>
      <FormMessage error={error} />
      <Summary portfolio={data} />
      <Manage portfolio={data} select={select} />
      <h2>Open positions</h2>
      <OpenPositions portfolio={data} editable />
      <h2>Performance</h2>
      <Performance id={data.id} marketTime={marketTime} />
      <h2>Recent orders</h2>
      <Orders id={data.id} marketTime={marketTime} />
      <h2>Closed positions</h2>
      <ClosedPositions positions={data.closed_positions} />
      <h2>Transactions</h2>
      <Transactions id={data.id} marketTime={marketTime} />
    </>
  );
}

export function PortfolioPage() {
  return (
    <PortfolioGate title="Portfolio">
      {(current, _market, marketTime, select) => (
        <Content key={current.id} current={current} marketTime={marketTime} select={select} />
      )}
    </PortfolioGate>
  );
}
