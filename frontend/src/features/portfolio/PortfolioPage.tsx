import { useState } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { Dialog, Failure, Loading, Panel } from "../../lib/ui";
import { Orders } from "../orders/Orders";
import { Transactions } from "../orders/Transactions";
import { RiskSummary } from "../risk/Risk";
import { Allocation } from "./Allocation";
import { usePortfolioChange, usePortfolioData, type Portfolio, type PortfolioSummary } from "./api";
import { money } from "./format";
import { DailyResults, Performance } from "./Performance";
import { CreatePortfolio, PortfolioGate } from "./PortfolioGate";
import { ClosedPositions, OpenPositions } from "./Positions";
import { Summary } from "./Summary";

function Reset({ portfolio, select }: { portfolio: Portfolio; select: (id: number) => void }) {
  const reset = usePortfolioChange<PortfolioSummary>();
  const [asked, setAsked] = useState(false);
  return (
    <>
      <button type="button" className="secondary" onClick={() => setAsked(true)}>Reset this portfolio</button>
      {asked && (
        <Dialog title={`Reset “${portfolio.name}”?`} onClose={() => setAsked(false)}>
          <p>
            Its positions and history leave your account, and it starts again with {money(portfolio.initial_cash)}. You cannot
            undo this.
          </p>
          <FormMessage error={reset.error} />
          <div className="actions">
            <button type="button" className="secondary" onClick={() => setAsked(false)}>Cancel</button>
            <button
              type="button" className="danger" disabled={reset.isPending}
              onClick={() => reset.mutate({ path: `/${portfolio.id}/reset`, method: "POST" }, { onSuccess: ({ id }) => select(id) })}
            >
              Yes, start again
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}

function Manage({ portfolio, select }: { portfolio: Portfolio; select: (id: number) => void }) {
  const rename = usePortfolioChange();
  return (
    <Panel title="Manage your portfolios" className="span-12">
      <div className="grid">
        <form
          className="inline span-6"
          onSubmit={(event) => {
            event.preventDefault();
            const body = { name: text(new FormData(event.currentTarget), "name") };
            rename.mutate({ path: `/${portfolio.id}`, method: "PATCH", body });
          }}
        >
          <Field key={portfolio.name} label="Name of this portfolio" name="name" required maxLength={100} defaultValue={portfolio.name} />
          <button type="submit" className="secondary" disabled={rename.isPending}>Rename</button>
          <Reset portfolio={portfolio} select={select} />
          <FormMessage error={rename.error} success={rename.isSuccess && "Renamed."} />
        </form>
        <div className="span-6"><CreatePortfolio onCreated={select} /></div>
      </div>
    </Panel>
  );
}

function Overview({ current, marketTime, select }: { current: PortfolioSummary; marketTime: string; select: (id: number) => void }) {
  const { data, error, isPending, refetch } = usePortfolioData<Portfolio>(current.id, "", marketTime);
  if (isPending) return <div className="panel"><Loading /></div>;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  return (
    <div className="stack">
      <Summary portfolio={data} />
      <div className="grid">
        <Panel title="Performance" className="span-8"><Performance id={data.id} marketTime={marketTime} /></Panel>
        <Panel title="Asset allocation" className="span-4"><Allocation portfolio={data} /></Panel>
        <Panel title="Open positions"><OpenPositions portfolio={data} editable /></Panel>
        <Panel title="Daily results" className="span-8"><DailyResults id={data.id} marketTime={marketTime} /></Panel>
        <Panel title="Risk" className="span-4" actions={<Link to="/risk">Full risk report</Link>}>
          <RiskSummary id={data.id} marketTime={marketTime} />
        </Panel>
        <Manage portfolio={data} select={select} />
      </div>
    </div>
  );
}

export function PortfolioPage() {
  return (
    <PortfolioGate title="Portfolio">
      {(current, _market, marketTime, select) => (
        <Overview key={current.id} current={current} marketTime={marketTime} select={select} />
      )}
    </PortfolioGate>
  );
}

function History({ id, marketTime }: { id: number; marketTime: string }) {
  const { data, error, isPending, refetch } = usePortfolioData<Portfolio>(id, "", marketTime);
  return (
    <div className="stack">
      <Panel title="Transactions"><Transactions id={id} marketTime={marketTime} /></Panel>
      <Panel title="Orders"><Orders id={id} marketTime={marketTime} /></Panel>
      <Panel title="Closed positions">
        {isPending && <Loading />}
        {!data && <Failure error={error} onRetry={() => void refetch()} />}
        {data && <ClosedPositions positions={data.closed_positions} />}
      </Panel>
    </div>
  );
}

export function HistoryPage() {
  return (
    <PortfolioGate title="Orders and transactions">
      {(current, _market, marketTime) => <History key={current.id} id={current.id} marketTime={marketTime} />}
    </PortfolioGate>
  );
}
