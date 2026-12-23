const amount = (value: number) =>
  Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function money(value: number): string {
  return `${value < 0 && amount(value) !== "0.00" ? "−" : ""}$${amount(value)}`;
}

export function percent(share: number, digits = 1): string {
  const text = (share * 100).toFixed(digits);
  // No “−0.0%”.
  return `${Number(text) === 0 ? text.replace("-", "") : text.replace("-", "−")}%`;
}

/** Two decimals, with a real minus sign and no “−0.00”. */
export function ratio(value: number): string {
  return (Math.round(value * 100) / 100 || 0).toFixed(2).replace("-", "−");
}

export function formatQuantity(value: number): string {
  return value.toLocaleString("en-US", { maximumFractionDigits: 4 });
}

/** A profit or a loss. The arrow and the sign carry the direction. */
export function Gain({ value }: { value: number }) {
  if (amount(value) === "0.00") return <>$0.00</>;
  return value > 0 ? <span className="up">▲ +{money(value)}</span> : <span className="down">▼ {money(value)}</span>;
}
