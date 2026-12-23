import { Search as SearchIcon, X } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useAuth } from "../features/auth/AuthContext";
import { useMarket } from "../features/market/api";
import { CLASSES } from "../features/market/format";
import { adminSections, allowed, sections } from "../navigation";

interface Result {
  path: string;
  name: string;
  detail: string;
}

/** Finds an asset or a page. "/" reaches it from the keyboard. */
export function Search() {
  const { can } = useAuth();
  const { data } = useMarket();
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  // Small screens show a button first.
  const [expanded, setExpanded] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const list = useId();

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (event.key !== "/" || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
      event.preventDefault();
      input.current?.focus();
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, []);

  const results = useMemo<Result[]>(() => {
    const wanted = text.trim().toLowerCase();
    if (!wanted) return [];
    const matches = (...values: string[]) => values.some((value) => value.toLowerCase().includes(wanted));
    const assets = (data?.quotes ?? [])
      .filter(({ symbol, name }) => matches(symbol, name))
      .toSorted((a, b) => Number(b.symbol.toLowerCase().startsWith(wanted)) - Number(a.symbol.toLowerCase().startsWith(wanted)))
      .map(({ symbol, name, asset_class: type }) => ({
        path: `/market/${symbol}`, name: symbol,
        detail: `${name}, ${CLASSES.find(({ id }) => id === type)?.title.toLowerCase()}`,
      }));
    const pages = [...allowed(sections, can), ...allowed(adminSections, can)].flatMap((section) =>
      section.pages
        .filter(({ label }) => matches(label, section.label))
        .map(({ path, label }) => ({ path, name: label, detail: `Page, ${section.label}` })),
    );
    return [...assets, ...pages].slice(0, 8);
  }, [text, data, can]);

  const close = () => {
    setText("");
    setOpen(false);
    setExpanded(false);
    input.current?.blur();
  };
  const go = (result: Result | undefined) => {
    if (!result) return;
    close();
    void navigate(result.path);
  };

  return (
    <div className={expanded ? "search search-open" : "search"}>
      <button
        type="button" className="ghost icon search-button" aria-label="Open the search"
        onClick={() => {
          setExpanded(true);
          setTimeout(() => input.current?.focus());
        }}
      >
        <SearchIcon size={18} />
      </button>
      <div className="search-box">
        <SearchIcon size={16} aria-hidden="true" />
        <input
          ref={input} type="search" role="combobox" aria-label="Search assets and pages" placeholder="Search assets and pages"
          aria-expanded={open && results.length > 0} aria-controls={list} aria-autocomplete="list" autoComplete="off"
          aria-activedescendant={open && results[active] ? `${list}-${active}` : undefined}
          value={text}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onChange={(event) => {
            setText(event.target.value);
            setActive(0);
            setOpen(true);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") close();
            if (event.key === "Enter") go(results[active]);
            if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
            event.preventDefault();
            const step = event.key === "ArrowDown" ? 1 : -1;
            setActive((active + step + results.length) % Math.max(results.length, 1));
          }}
        />
        <kbd aria-hidden="true">/</kbd>
        <button type="button" className="ghost icon search-close" aria-label="Close the search" onClick={close}><X size={18} /></button>
      </div>
      {open && text.trim() !== "" && (
        <ul id={list} role="listbox" aria-label="Results" className="search-results">
          {results.length === 0 && <li className="muted">Nothing matches “{text.trim()}”.</li>}
          {results.map((result, index) => (
            <li
              key={result.path} id={`${list}-${index}`} role="option" aria-selected={index === active}
              // The press comes before the input loses the focus.
              onMouseDown={(event) => {
                event.preventDefault();
                go(result);
              }}
              onMouseEnter={() => setActive(index)}
            >
              <strong>{result.name}</strong>
              <span>{result.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
