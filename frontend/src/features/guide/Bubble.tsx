import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { Language } from "./api";
import { Toro } from "./art";
import { LanguageSwitch } from "./LanguageSwitch";
import { WORDS } from "./words";

/** A rectangle of the screen, in pixels of the window. */
export interface Area {
  top: number;
  left: number;
  width: number;
  height: number;
}

const EDGE = 8;
/** Between the frame and the bubble. */
const GAP = 14;
const FRAME = 5;
const WIDTH = 400;
/** Under this height, the keyboard of the phone is open: the bubble gets smaller. */
const SHORT = 420;

/** Under the target if there is room, else above it. A target too tall for both keeps its top visible. */
export function place(target: Area | null, screen: Area, bubble: { width: number; height: number }) {
  const bottom = screen.top + screen.height;
  const lowest = Math.max(screen.top + EDGE, bottom - bubble.height - EDGE);
  const centre = target ? target.left + target.width / 2 : screen.left + screen.width / 2;
  const left = Math.min(Math.max(centre - bubble.width / 2, screen.left + EDGE), screen.left + screen.width - bubble.width - EDGE);
  if (!target) return { left, top: lowest };
  const under = target.top + target.height + GAP;
  if (under <= lowest) return { left, top: Math.max(under, screen.top + EDGE) };
  const above = target.top - GAP - bubble.height;
  if (above >= screen.top + EDGE) return { left, top: Math.min(above, lowest) };
  // Next to it, on a wide screen.
  const right = target.left + target.width + GAP;
  if (right + bubble.width + EDGE <= screen.left + screen.width) return { left: right, top: Math.min(Math.max(target.top, screen.top + EDGE), lowest) };
  const before = target.left - GAP - bubble.width;
  if (before >= screen.left + EDGE) return { left: before, top: Math.min(Math.max(target.top, screen.top + EDGE), lowest) };
  return { left, top: lowest };
}

const TABBABLE = "a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), [tabindex='0']";
const inside = (element: HTMLElement) =>
  [...(element.matches(TABBABLE) ? [element] : []), ...element.querySelectorAll<HTMLElement>(TABBABLE)];

/** The keyboard goes from the framed element to the bubble and back, however far they are in the page. */
function useBridge(bubble: React.RefObject<HTMLElement | null>, find: () => HTMLElement | null) {
  useEffect(() => {
    const move = (event: KeyboardEvent) => {
      if (event.key !== "Tab" || !bubble.current) return;
      const element = find();
      if (!element) return;
      const [target, buttons] = [inside(element), inside(bubble.current)];
      const [from, to] = event.shiftKey ? [0, -1] : [-1, 0];
      const active = document.activeElement;
      const next = active === target.at(from) ? buttons.at(to) : active === buttons.at(from) ? target.at(to) : undefined;
      if (!next) return;
      event.preventDefault();
      next.focus();
    };
    document.addEventListener("keydown", move);
    return () => document.removeEventListener("keydown", move);
  }, [bubble, find]);
}

export function Bubble({ container, target, screen, find, title, share, text, language, children, onLanguage, onBack, onLater, onQuit }: {
  container: HTMLElement;
  target: Area | null;
  screen: Area;
  find: () => HTMLElement | null;
  title: string;
  /** Part of the mission already done, from 0 to 1. */
  share: number;
  text: string;
  language: Language;
  /** The buttons that go forward. */
  children: ReactNode;
  onLanguage: (language: Language) => void;
  onBack: () => void;
  onLater: () => void;
  onQuit: () => void;
}) {
  const bubble = useRef<HTMLElement>(null);
  const [height, setHeight] = useState(0);
  const isShort = screen.height < SHORT;
  const width = Math.min(WIDTH, screen.width - 2 * EDGE);
  useLayoutEffect(() => {
    setHeight(bubble.current?.offsetHeight ?? 0);
  }, [text, children, isShort, width, container]);
  useBridge(bubble, find);
  // A wide table goes past the edge of a phone: its frame stays on the screen.
  const [start, end] = target ? [Math.max(target.left - FRAME, 1), Math.min(target.left + target.width + FRAME, screen.left + screen.width - 1)] : [0, 0];
  const spot = target && { top: target.top - FRAME, left: start, width: Math.max(0, end - start), height: target.height + 2 * FRAME };
  return createPortal(
    <>
      {spot && <div className="guide-spot" style={spot} aria-hidden="true" />}
      <section
        ref={bubble} className={isShort ? "guide-bubble guide-short" : "guide-bubble"} lang={language} aria-label={WORDS.guide[language]}
        style={{ ...place(target, screen, { width, height }), width }}
      >
        <div className="guide-top">
          <strong>{title}</strong>
          <progress max={1} value={share} aria-label={title} />
          <LanguageSwitch value={language} onChange={onLanguage} />
        </div>
        {!isShort && <Toro className="guide-toro" />}
        <p id="guide-text" aria-live="polite">{text}</p>
        <div className="guide-buttons">
          <button type="button" className="ghost" onClick={onBack}>{WORDS.back[language]}</button>
          <button type="button" className="ghost" onClick={onLater}>{WORDS.later[language]}</button>
          <button type="button" className="ghost" onClick={onQuit}>{WORDS.quit[language]}</button>
          <span className="guide-forward">{children}</span>
        </div>
      </section>
    </>,
    container,
  );
}
