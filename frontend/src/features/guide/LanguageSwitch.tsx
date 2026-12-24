import type { Language } from "./api";
import { WORDS } from "./words";

const LANGUAGES = [{ id: "fr", name: "Français" }, { id: "en", name: "English" }] as const;

export function LanguageSwitch({ value, onChange }: { value: Language; onChange: (language: Language) => void }) {
  return (
    <span className="guide-languages" role="group" aria-label={WORDS.language[value]}>
      {LANGUAGES.map(({ id, name }) => (
        <button key={id} type="button" lang={id} aria-label={name} aria-pressed={id === value} onClick={() => onChange(id)}>{id.toUpperCase()}</button>
      ))}
    </span>
  );
}
