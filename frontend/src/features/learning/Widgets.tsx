import { useState, type ReactNode } from "react";
import { Gain, money, percent } from "../portfolio/format";
import type { Widget } from "./api";

function Slider({ label, value, min, max, step, show, onChange }: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  show: (value: number) => string;
  onChange: (value: number) => void;
}) {
  return (
    <label className="field">
      <span>{label}: {show(value)}</span>
      <input
        type="range" min={min} max={max} step={step} value={value} aria-valuetext={show(value)}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

const Result = ({ children }: { children: ReactNode }) => <p role="status">{children}</p>;

// Same rates as the default parameters of the platform.
const COSTS = { commission: 0.001, spread: 0.0005, slippage: 0.0005 };

function Cost() {
  const [amount, setAmount] = useState(5000);
  const [trades, setTrades] = useState(20);
  const rate = COSTS.commission + COSTS.spread + COSTS.slippage;
  const total = amount * trades * rate;
  return (
    <>
      <Slider label="Amount of each trade" value={amount} min={500} max={50_000} step={500} show={money} onChange={setAmount} />
      <Slider label="Trades in the year, purchases and sales" value={trades} min={2} max={500} step={2} show={String} onChange={setTrades} />
      <Result>
        Each trade costs {money(amount * rate)} ({percent(rate, 2)}). In a year, you pay <strong>{money(total)}</strong>: the
        same {money(amount)} must earn {percent(total / amount)} only to pay the costs.
      </Result>
    </>
  );
}

const COUPON = 4;

function bondPrice(rate: number, years: number): number {
  const discount = 1 + rate / 100;
  let price = 100 / discount ** years;
  for (let year = 1; year <= years; year += 1) price += COUPON / discount ** year;
  return price;
}

function Bond() {
  const [rate, setRate] = useState(5);
  const [years, setYears] = useState(10);
  const price = bondPrice(rate, years);
  return (
    <>
      <Slider label="Rate of new bonds" value={rate} min={0} max={10} step={0.25} show={(value) => `${value.toFixed(2)}%`} onChange={setRate} />
      <Slider label="Years before the maturity" value={years} min={1} max={30} step={1} show={String} onChange={setYears} />
      <Result>
        Your bond pays {COUPON}% a year and was worth 100.00. It is now worth <strong>{price.toFixed(2)}</strong>, a change
        of {percent(price / 100 - 1)}.
      </Result>
    </>
  );
}

function Currency() {
  const [bought, setBought] = useState(1.1);
  const [sold, setSold] = useState(1.13);
  const euros = 1000 / bought;
  return (
    <>
      <Slider label="EURUSD when you buy" value={bought} min={0.9} max={1.3} step={0.01} show={(value) => value.toFixed(2)} onChange={setBought} />
      <Slider label="EURUSD when you sell" value={sold} min={0.9} max={1.3} step={0.01} show={(value) => value.toFixed(2)} onChange={setSold} />
      <Result>
        With $1,000.00 you buy €{euros.toFixed(2)}. You sell them for {money(euros * sold)}.
        Result before costs: <Gain value={euros * sold - 1000} />
      </Result>
    </>
  );
}

const RISKS = [0.2, 0.2] as const;

function Mix() {
  const [part, setPart] = useState(50);
  const [correlation, setCorrelation] = useState(0);
  const [a, b] = [(part / 100) * RISKS[0], (1 - part / 100) * RISKS[1]];
  const volatility = Math.sqrt(Math.max(0, a * a + b * b + 2 * correlation * a * b));
  return (
    <>
      <Slider label="Part in asset A" value={part} min={0} max={100} step={5} show={(value) => `${value}%`} onChange={setPart} />
      <Slider label="Correlation of A and B" value={correlation} min={-1} max={1} step={0.1} show={(value) => value.toFixed(1).replace("-", "−")} onChange={setCorrelation} />
      <Result>
        Each asset alone has a volatility of 20%. The mix has a volatility of <strong>{percent(volatility)}</strong>.
      </Result>
    </>
  );
}

const WIDGETS: Record<Widget, { title: string; show: () => ReactNode }> = {
  cost: { title: "Cost of trading", show: Cost },
  bond: { title: "Price of a bond", show: Bond },
  currency: { title: "A trade in euros", show: Currency },
  mix: { title: "Two assets together", show: Mix },
};
export const WIDGET_NAMES = Object.entries(WIDGETS).map(([name, { title }]) => ({ name, title }));

export function WidgetCard({ name }: { name: Widget }) {
  const { title, show: Content } = WIDGETS[name];
  return (
    <div className="card widget" role="group" aria-label={title}>
      <h3>Try it: {title.toLowerCase()}</h3>
      <Content />
    </div>
  );
}
