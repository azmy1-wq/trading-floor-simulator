/** Reads the page through its `data-guide` names, never through its texts or its styles. */

const isVisible = (element: Element) => element.checkVisibility?.({ visibilityProperty: true }) ?? true;

/** The first visible element with this name: a phone and a computer do not show the same menu. */
export function find(name: string): HTMLElement | null {
  const all = document.querySelectorAll<HTMLElement>(`[data-guide="${name}"]`);
  return [...all].find(isVisible) ?? null;
}

export function findFirst(names: string[]): HTMLElement | null {
  for (const name of names) {
    const element = find(name);
    if (element) return element;
  }
  return null;
}

export const valueOf = (name: string) => (find(name) as HTMLInputElement | HTMLSelectElement | null)?.value ?? "";
export const isPressed = (name: string) => find(name)?.getAttribute("aria-pressed") === "true";

export interface Ticket {
  symbol: string;
  price: number;
  cash: number;
  held: number;
  purpose: string;
}

/** The order form, when it is on the page. */
export function readTicket(): Ticket | null {
  const data = find("ticket")?.dataset;
  if (!data) return null;
  return {
    symbol: data.symbol ?? "", purpose: data.purpose ?? "personal",
    price: Number(data.price), cash: Number(data.cash), held: Number(data.held),
  };
}

/** An open window of the browser hides everything else, the guide included: it must then be inside. */
export const openWindow = () => document.querySelector<HTMLElement>("dialog[open]:not(.guide-screen)");

export const isCalm = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
