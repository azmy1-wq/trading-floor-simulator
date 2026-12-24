/** What the pages tell the guide. A page never needs the guide to work: nobody may be listening. */
export interface Signals {
  /** `checked` and `refused` answer the review or the confirmation; `offline` and `closed` are failures. */
  order: { side: "buy" | "sell"; status: "checked" | "filled" | "pending" | "cancelled" | "refused" | "closed" | "offline" };
  proposal: undefined;
  strategy: undefined;
  stress: undefined;
  quote: undefined;
  quiz: undefined;
  assistant: undefined;
  scenario: undefined;
}

type Name = keyof Signals;

/** The last value of each signal since the start of the mission. */
const last = new Map<Name, unknown>();

export function report<N extends Name>(name: N, ...[detail]: Signals[N] extends undefined ? [] : [Signals[N]]) {
  last.set(name, detail ?? true);
}

export const received = (name: Name) => last.has(name);
export const lastOrder = () => last.get("order") as Signals["order"] | undefined;
export const forgetSignals = () => last.clear();
