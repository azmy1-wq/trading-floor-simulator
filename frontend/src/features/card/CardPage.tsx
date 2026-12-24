import { Eye, EyeOff, Gift, Nfc, ShoppingBag, Snowflake } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Field, FormMessage, text } from "../../lib/forms";
import { Empty, Failure, Loading, Page, Panel } from "../../lib/ui";
import { moment } from "../learning/api";
import { money } from "../portfolio/format";
import { BALANCE_LABEL, useCard, useCardChange, useReveal, type CardEntry, type DemoCard } from "./api";
import { VirtualCard } from "./VirtualCard";

const SHOWN_MS = 30_000;

export function LimitBar({ card }: { card: Pick<DemoCard, "spent_this_month" | "monthly_limit"> }) {
  const share = Math.min(1, card.spent_this_month / card.monthly_limit);
  return (
    <div className="exposure">
      <span>Spent this month</span>
      <span className="number">{money(card.spent_this_month)} of {money(card.monthly_limit)}</span>
      <span className="bar" aria-hidden="true"><span className={share >= 1 ? "over" : undefined} style={{ width: `${share * 100}%` }} /></span>
    </div>
  );
}

export function Entries({ entries }: { entries: CardEntry[] }) {
  if (entries.length === 0) return <Empty title="No movement yet">Rewards and demo purchases appear here.</Empty>;
  return (
    <ul className="events">
      {entries.map((entry) => {
        const Icon = entry.kind === "reward" ? Gift : ShoppingBag;
        return (
          <li key={entry.id}>
            <Icon size={16} aria-hidden="true" />
            <p>{entry.label}</p>
            <span className={entry.amount > 0 ? "number up" : "number"}>{entry.amount > 0 && "+"}{money(entry.amount)}</span>
            <small>{moment(entry.created_at)}, {entry.kind === "reward" ? "promotional credit" : "demo purchase"}</small>
          </li>
        );
      })}
    </ul>
  );
}

function Switch({ guide, label, detail, isOn, disabled, icon, onChange }: {
  guide?: string; label: string; detail: string; isOn: boolean; disabled: boolean; icon: ReactNode; onChange: (isOn: boolean) => void;
}) {
  return (
    <div className="switch-line">
      {icon}
      <div><strong>{label}</strong><small>{detail}</small></div>
      <button type="button" role="switch" aria-checked={isOn} aria-label={label} data-guide={guide} className="switch" disabled={disabled} onClick={() => onChange(!isOn)}><span /></button>
    </div>
  );
}

function Controls({ card }: { card: DemoCard }) {
  const change = useCardChange();
  const set = (body: Partial<Pick<DemoCard, "is_frozen" | "is_contactless" | "monthly_limit">>) => change.mutate({ method: "PATCH", body });
  return (
    <>
      <Switch
        guide="card-freeze" label="Freeze the card" detail={card.is_frozen ? "Every purchase is refused until you unfreeze it." : "Refuse every purchase, at once."}
        isOn={card.is_frozen} disabled={change.isPending} icon={<Snowflake size={18} />} onChange={(is_frozen) => set({ is_frozen })}
      />
      <Switch
        label="Contactless" detail="Shows the contactless mark on the card." isOn={card.is_contactless}
        disabled={change.isPending} icon={<Nfc size={18} />} onChange={(is_contactless) => set({ is_contactless })}
      />
      <LimitBar card={card} />
      <form
        className="inline spaced" key={card.monthly_limit}
        onSubmit={(event) => {
          event.preventDefault();
          set({ monthly_limit: Number(text(new FormData(event.currentTarget), "limit")) });
        }}
      >
        <Field label="Monthly limit (USD)" name="limit" type="number" min="10" max="5000" step="1" required defaultValue={card.monthly_limit} />
        <button type="submit" className="secondary" disabled={change.isPending}>Save the limit</button>
      </form>
      <FormMessage error={change.error} />
    </>
  );
}

function DemoPurchase({ card }: { card: DemoCard }) {
  const buy = useCardChange();
  const [last, setLast] = useState("");
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const body = { merchant: text(form, "merchant"), amount: Number(text(form, "amount")) };
        buy.mutate({ path: "/purchases", method: "POST", body }, { onSuccess: () => setLast(`${money(body.amount)} at “${body.merchant}”`) });
      }}
    >
      <p className="muted message">Try the limit and the freeze with an imaginary shop. No payment is made.</p>
      <div className="pair">
        <label className="field">
          <span>Shop</span>
          <select name="merchant">{card.merchants.map((name) => <option key={name}>{name}</option>)}</select>
        </label>
        <Field label="Amount (USD)" name="amount" type="number" min="0.01" max="5000" step="0.01" required defaultValue="5" />
      </div>
      <FormMessage error={buy.error} success={buy.isSuccess && `Demo purchase accepted: ${last}.`} />
      <button type="submit" disabled={buy.isPending}>Make a demo purchase</button>
    </form>
  );
}

function Hub({ card }: { card: DemoCard }) {
  const reveal = useReveal();
  const { data: secrets, reset } = reveal;
  useEffect(() => {
    if (!secrets) return;
    const timer = setTimeout(reset, SHOWN_MS);
    return () => clearTimeout(timer);
  }, [secrets, reset]);
  return (
    <div className="card-hub">
      <div className="stack">
        <section className="panel card-front" data-guide="card" aria-label="Card and balance">
          <VirtualCard card={card} secrets={secrets} />
          <div className="card-balance">
            <span>{BALANCE_LABEL}</span>
            <strong>{money(card.balance)}</strong>
            <small>Not money: it cannot be withdrawn or spent in a real shop.</small>
          </div>
          <div className="actions">
            <button type="button" className="pill" disabled={reveal.isPending} onClick={() => (secrets ? reset() : reveal.mutate())}>
              {secrets ? <EyeOff size={17} /> : <Eye size={17} />} {secrets ? "Hide the details" : "Show the details"}
            </button>
            <Link className="button secondary pill" to="/learn">Earn rewards</Link>
          </div>
          {secrets && <p className="muted message" role="status">Hidden again after 30 seconds. The number is invalid on purpose: no payment network accepts it.</p>}
          <FormMessage error={reveal.error} />
        </section>
        <Panel title="Rewards and purchases"><Entries entries={card.entries} /></Panel>
      </div>
      <div className="stack">
        <Panel title="Controls"><Controls card={card} /></Panel>
        <Panel title="Demo purchase"><DemoPurchase card={card} /></Panel>
        <p className="notice message">
          This card was not issued by a bank. A real Mastercard needs a licensed issuer, identity checks and the approval of the
          network, so its logo does not appear here.
        </p>
      </div>
    </div>
  );
}

export function CardPage() {
  const { data, error, isPending, refetch } = useCard();
  return (
    <Page title="Your demo card" description="A virtual card that receives your learning rewards, with the controls of a real one.">
      {isPending && <div className="panel"><Loading /></div>}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && <Hub card={data} />}
    </Page>
  );
}

/** Panel of the dashboard. */
export function CardPanel() {
  const { data, error, isPending, refetch } = useCard();
  if (isPending) return <Loading />;
  if (!data) return <Failure error={error} onRetry={() => void refetch()} />;
  return (
    <div className="card-widget">
      <VirtualCard card={data} />
      <div>
        <div className="card-balance"><span>{BALANCE_LABEL}</span><strong>{money(data.balance)}</strong></div>
        <LimitBar card={data} />
        {data.entries[0] && <p className="muted message">Last movement: {data.entries[0].label}, {money(data.entries[0].amount)}</p>}
      </div>
    </div>
  );
}
