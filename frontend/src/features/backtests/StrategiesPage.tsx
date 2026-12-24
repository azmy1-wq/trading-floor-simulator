import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { moment } from "../../lib/dates";
import { api } from "../../lib/api";
import { Field, FormMessage, text } from "../../lib/forms";
import { ConfirmButton, Empty, Loading, Page, Panel } from "../../lib/ui";
import { useMarket, type Quote } from "../market/api";
import { formatDate } from "../market/format";
import { report } from "../guide/signals";
import { STRATEGIES, TYPES, type Backtest, type StrategyType, type Summary } from "./api";
import { Comparison } from "./Comparison";

const SAVED = ["backtests"];

/** Calendar arithmetic on dates written as 2026-01-31. */
function shift(day: string, { years = 0, days = 0 }: { years?: number; days?: number }): string {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCFullYear(date.getUTCFullYear() + years, date.getUTCMonth(), date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function StrategyChoice({ type, chosen, onChange }: { type: StrategyType; chosen: boolean; onChange: (on: boolean) => void }) {
  const { title, rule, settings } = STRATEGIES[type];
  return (
    <div className="card">
      <label>
        <input type="checkbox" checked={chosen} onChange={(event) => onChange(event.target.checked)} /> <strong>{title}</strong>
      </label>
      <p className="muted">{rule}</p>
      {chosen && settings.map(({ name, label, value, min, max }) => (
        <Field
          key={name} label={label} name={`${type}.${name}`} type="number" required
          min={min} max={max} defaultValue={value} hint={`From ${min} to ${max}`}
        />
      ))}
    </div>
  );
}

function NewTest({ quotes, marketDate }: { quotes: Quote[]; marketDate: string }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [chosen, setChosen] = useState<StrategyType[]>(TYPES);
  // The first proposal stays while the market moves on.
  const [end] = useState(() => shift(marketDate, { days: -1 }));
  const run = useMutation({
    mutationFn: (body: unknown) => api<Backtest>("/backtests", { method: "POST", body }),
    onSuccess: (test) => {
      queryClient.setQueryData([...SAVED, test.id], test);
      void queryClient.invalidateQueries({ queryKey: SAVED, exact: true });
      report("strategy");
      void navigate(`/strategies/${test.id}`);
    },
  });
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        run.mutate({
          symbol: text(form, "symbol"),
          start: text(form, "start"),
          end: text(form, "end"),
          initial_cash: text(form, "initial_cash"),
          strategies: TYPES.filter((type) => chosen.includes(type)).map((type) => ({
            type,
            ...Object.fromEntries(STRATEGIES[type].settings.map(({ name }) => [name, Number(text(form, `${type}.${name}`))])),
          })),
        });
      }}
    >
      <div className="row">
        <label className="field">
          <span>Asset</span>
          <select name="symbol" data-guide="strategy-asset" defaultValue="AAPL">
            {quotes.filter((quote) => quote.asset_class !== "bond").map(({ symbol, name }) => (
              <option key={symbol} value={symbol}>{name} ({symbol})</option>
            ))}
          </select>
        </label>
        <Field label="From" name="start" type="date" required defaultValue={shift(end, { years: -2 })} />
        <Field label="To" name="end" type="date" required defaultValue={end} max={shift(marketDate, { days: -1 })} />
        <Field label="Starting cash (USD)" name="initial_cash" type="number" required min={100} step="0.01" defaultValue={10000} />
      </div>
      <div className="cards choices">
        {TYPES.map((type) => (
          <StrategyChoice
            key={type} type={type} chosen={chosen.includes(type)}
            onChange={(on) => setChosen(on ? [...chosen, type] : chosen.filter((other) => other !== type))}
          />
        ))}
      </div>
      <FormMessage error={run.error} />
      <button type="submit" data-guide="strategy-run" disabled={run.isPending || chosen.length === 0}>
        {run.isPending ? "Testing…" : "Run the test"}
      </button>
    </form>
  );
}

function Saved() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const current = Number(useParams().id);
  const saved = useQuery({ queryKey: SAVED, queryFn: () => api<Summary[]>("/backtests") });
  const remove = useMutation({
    mutationFn: (id: number) => api<undefined>(`/backtests/${id}`, { method: "DELETE" }),
    onSuccess: async (_, id) => {
      if (id === current) await navigate("/strategies");
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: SAVED, exact: true }),
  });
  if (saved.isPending) return <Loading />;
  return (
    <>
      <FormMessage error={saved.error ?? remove.error} />
      {saved.data?.length === 0 && <Empty title="No test yet">Each test you run is kept here.</Empty>}
      {saved.data && saved.data.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Asset</th>
                <th scope="col">Period</th>
                <th scope="col">Strategies</th>
                <th scope="col">Run on</th>
                <th scope="col">Delete</th>
              </tr>
            </thead>
            <tbody>
              {saved.data.map((test) => (
                <tr key={test.id}>
                  <th scope="row"><Link to={`/strategies/${test.id}`}>{test.symbol}</Link></th>
                  <td className="nowrap">{formatDate(test.start_date)} to {formatDate(test.end_date)}</td>
                  <td>{test.strategies.map((type) => STRATEGIES[type].title).join(", ")}</td>
                  <td className="nowrap">{moment(test.created_at)}</td>
                  <td>
                    <ConfirmButton
                      label="Delete" name={`Delete the test of ${test.symbol} number ${test.id}`} question={`Delete this test of ${test.symbol}?`}
                      disabled={remove.isPending} onConfirm={() => remove.mutate(test.id)}
                    >
                      Its results are lost. You can run the same test again.
                    </ConfirmButton>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function Opened({ id }: { id: number }) {
  // A finished test never changes.
  const test = useQuery({
    queryKey: [...SAVED, id], queryFn: () => api<Backtest>(`/backtests/${id}`), staleTime: Infinity,
  });
  if (test.isPending) return <Loading />;
  return test.data ? <div data-guide="strategy-result"><Comparison key={id} test={test.data} /></div> : <FormMessage error={test.error} />;
}

export function StrategiesPage() {
  const { id } = useParams();
  const market = useMarket();
  const clock = market.data?.clock;
  return (
    <Page
      title="Strategy tests"
      description="Test simple trading rules on past prices. The rule decides at the close of a day, and the trade takes place at the next opening, so it never uses a price that was not known yet."
    >
      {id !== undefined && <Opened id={Number(id)} />}
      <Panel title="New test">
        <FormMessage error={market.error} />
        {market.data && !clock && <Empty title="The first data import is in progress">Tests open when it ends.</Empty>}
        {market.data && clock && <NewTest quotes={market.data.quotes} marketDate={clock.market_time.slice(0, 10)} />}
      </Panel>
      <Panel title="Saved tests"><Saved /></Panel>
    </Page>
  );
}
