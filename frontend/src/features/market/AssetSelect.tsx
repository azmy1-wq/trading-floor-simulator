import type { Quote } from "./api";
import { CLASSES } from "./format";

export function AssetSelect({ quotes, value, onChange, label = "Asset" }: {
  quotes: Quote[];
  value: string;
  onChange: (symbol: string) => void;
  label?: string;
}) {
  return (
    <label className="picker">
      <span>{label}</span>
      <select data-guide="asset-picker" value={value} onChange={(event) => onChange(event.target.value)}>
        {!quotes.some(({ symbol }) => symbol === value) && <option value={value}>{value}</option>}
        {CLASSES.map(({ id, title }) => (
          <optgroup key={id} label={title}>
            {quotes.filter((quote) => quote.asset_class === id).map(({ symbol, name }) => (
              <option key={symbol} value={symbol}>{symbol}, {name}</option>
            ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
