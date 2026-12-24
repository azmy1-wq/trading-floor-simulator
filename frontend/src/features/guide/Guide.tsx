import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { isUnder } from "../../navigation";
import { useAssistant } from "../assistant/context";
import { useAuth } from "../auth/AuthContext";
import { useMarket } from "../market/api";
import { useGuide, type Progress } from "./api";
import { Bubble, type Area } from "./Bubble";
import { MedalScreen, MissionMap } from "./MissionMap";
import { allowedMissions, missionOf, type Mission, type MissionId, type Step, type Words, type World } from "./missions";
import { findFirst, isCalm, openWindow, readTicket } from "./screen";
import { forgetSignals } from "./signals";
import { WORDS } from "./words";
import "../../styles/guide.css";

const LOOK_MS = 200;
/** After this time, a missing element no longer holds the user back. */
export const PATIENCE_MS = 5_000;

/** Goes past the steps already done, and back to the ones that must be done again. */
export function settle(steps: Step[], from: number, world: World): number {
  let [index, now] = [from, world];
  // Each step is met twice at most: once to go back, once to go forward.
  for (let turn = 0; turn < steps.length * 2; turn += 1) {
    const step = steps[index];
    if (!step) return index;
    const unmet = step.done?.(now) ? undefined : step.needs?.find(([isMet]) => !isMet(now));
    if (unmet) index = steps.findIndex(({ id }) => id === unmet[1]);
    else if (step.done?.(now)) index += 1;
    else return index;
    // The press belonged to the step that has just ended.
    now = { ...now, tapped: false };
  }
  return index;
}

const NOTHING = { top: 0, left: 0, width: 0, height: 0 };

/** The part of the window that the keyboard of a phone leaves visible. */
function readScreen(): Area {
  const view = window.visualViewport;
  return view
    ? { top: view.offsetTop, left: view.offsetLeft, width: view.width, height: view.height }
    : { ...NOTHING, width: window.innerWidth, height: window.innerHeight };
}

/** The header and the bar of a phone cover the edges of the page. */
const EDGE = 70;
/** Between two attempts to bring the target into view while the page is still loading. */
const SCROLL_MS = 700;

const isInMenu = (element: Element) => element.closest("nav, header") !== null && element.closest(".panel") === null;

/** Brings the target into view. A menu never moves the page. */
function reveal(element: HTMLElement, screen: Area) {
  const isTall = element.offsetHeight > screen.height * 0.5;
  element.scrollIntoView?.({
    block: isInMenu(element) ? "nearest" : isTall ? "start" : "center",
    inline: isInMenu(element) ? "center" : "nearest",
    behavior: isCalm() ? "auto" : "smooth",
  });
}

function needsReveal(element: HTMLElement, { top, left, width, height }: Area, screen: Area) {
  if (isInMenu(element)) return left < screen.left || left + width > screen.left + screen.width;
  // On a tall element, only the start counts.
  const end = top + Math.min(height, screen.height * 0.3);
  return top < screen.top + (openWindow() ? 0 : EDGE) || end > screen.top + screen.height - EDGE;
}

const isOut = (target: Area, screen: Area) => target.top + target.height < screen.top + 40 || target.top > screen.top + screen.height - 40;

type State = "ready" | "loading" | "missing" | "covered" | "noPortfolio" | "away";

/** What the bubble shows at one moment. */
interface View {
  /** Step and framed element: the focus moves when one of them changes. */
  place: string;
  state: State;
  text: Words;
  target: Area | null;
  isOut: boolean;
  screen: Area;
  canContinue: boolean;
  hasOther: boolean;
  isOffline: boolean;
}

function Play({ mission, number, progress, save, onStart, onWin }: {
  mission: Mission;
  number: number;
  progress: Progress;
  save: (change: Partial<Progress>) => void;
  onStart: (mission: MissionId) => void;
  onWin: () => void;
}) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { data: market } = useMarket();
  const { steps } = mission;
  const index = Math.max(0, steps.findIndex(({ id }) => id === progress.step));
  const step = steps[index] as Step;
  /** After "Back", the guide waits for the user even if the step is already done. */
  const [isHeld, setIsHeld] = useState(false);
  const [view, setView] = useState<View>();
  const [container, setContainer] = useState<HTMLElement>(document.body);
  const memory = useRef({
    tapped: false, since: 0, isResuming: progress.step !== null,
    element: null as HTMLElement | null, hasScrolled: false, revealed: 0,
  });

  const find = useCallback(() => memory.current.element, []);

  const move = useCallback((next: number, isBack = false) => {
    Object.assign(memory.current, { tapped: false, since: Date.now(), element: null, hasScrolled: false });
    setIsHeld(isBack);
    const { id } = steps[next] ?? {};
    if (id) save({ step: id });
    else onWin();
  }, [steps, save, onWin]);

  const look = useCallback(() => {
    const now = memory.current;
    if (now.since === 0) now.since = Date.now();
    const world: World = { pathname, market, ticket: readTicket(), tapped: now.tapped };
    if (now.isResuming && world.ticket) {
      now.isResuming = false;
      const [isDone, id] = step.resume ?? [];
      if (isDone?.(world)) return move(steps.findIndex((item) => item.id === id));
    }
    if (!isHeld) {
      const next = settle(steps, index, world);
      if (next !== index) return move(next);
    }

    const window_ = openWindow();
    const isAway = step.page !== undefined && !isUnder(step.page, pathname);
    const names = typeof step.target === "function" ? step.target(world) : step.target ?? [];
    let element = isAway ? null : findFirst(names);
    let state: State = isAway ? "away" : "ready";
    if (element && window_ && !window_.contains(element)) [element, state] = [null, "covered"];
    else if (!element && !isAway && names.length > 0) {
      element = findFirst(["portfolio-create"]);
      state = element ? "noPortfolio" : Date.now() - now.since > PATIENCE_MS ? "missing" : "loading";
    }
    if (element) now.since = Date.now();

    const screen = readScreen();
    let area: Area | null = null;
    if (element) {
      const { top, left, width, height } = element.getBoundingClientRect();
      area = { top, left, width, height };
      const isNew = element !== now.element;
      // A page that is still loading pushes the target away. Once the user scrolls, the page is theirs.
      if (isNew || (!now.hasScrolled && Date.now() - now.revealed > SCROLL_MS && needsReveal(element, area, screen))) {
        now.revealed = Date.now();
        reveal(element, screen);
      }
    }
    now.element = element;
    const next: View = {
      place: `${step.id} ${element?.dataset.guide}`, state, target: area, screen,
      text: state !== "ready" ? WORDS[state] : typeof step.text === "function" ? step.text(world) : step.text,
      isOut: area !== null && isOut(area, screen),
      canContinue: state === "missing" || (state === "ready" && (!step.done || isHeld || step.canSkip?.(world) === true)),
      hasOther: state === "ready" && step.other !== undefined,
      isOffline: !navigator.onLine,
    };
    setView((old) => (JSON.stringify(old) === JSON.stringify(next) ? old : next));
    setContainer(window_ ?? document.body);
  }, [pathname, market, steps, step, index, isHeld, move]);

  useEffect(() => {
    // At once after the first drawing, then regularly: the pages do not announce their changes.
    const first = setTimeout(look);
    const timer = setInterval(look, LOOK_MS);
    const onClick = ({ target }: Event) => {
      if (!(target instanceof Node) || !memory.current.element?.contains(target)) return;
      memory.current.tapped = true;
      setIsHeld(false);
      // Once the page has answered to the press.
      setTimeout(look);
    };
    const onScroll = () => {
      memory.current.hasScrolled = true;
    };
    document.addEventListener("click", onClick, true);
    window.addEventListener("wheel", onScroll, { passive: true });
    window.addEventListener("touchmove", onScroll, { passive: true });
    window.addEventListener("scroll", look, true);
    window.visualViewport?.addEventListener("resize", look);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
      document.removeEventListener("click", onClick, true);
      window.removeEventListener("wheel", onScroll);
      window.removeEventListener("touchmove", onScroll);
      window.removeEventListener("scroll", look, true);
      window.visualViewport?.removeEventListener("resize", look);
    };
  }, [look]);

  // The keyboard of a phone hides the lower half of the page: the target comes back into view.
  const height = view?.screen.height;
  useEffect(() => {
    memory.current.hasScrolled = false;
  }, [height]);

  const showTarget = () => {
    if (memory.current.element) reveal(memory.current.element, view?.screen ?? readScreen());
  };

  // The focus follows the steps: on the button to press, or on "Continue" when there is only text to read.
  const forward = useRef<HTMLButtonElement>(null);
  const isAction = step.done !== undefined;
  const [place, state] = [view?.place, view?.state];
  useLayoutEffect(() => {
    const { element } = memory.current;
    if (document.activeElement instanceof HTMLInputElement) return;
    if (isAction && element?.matches("a, button")) element.focus({ preventScroll: true });
    else forward.current?.focus({ preventScroll: true });
  }, [place, isAction, state, container]);

  if (!view) return null;
  const { language } = progress;
  const goBack = () => {
    let previous = index;
    do {
      if (steps[previous]?.isBarrier) previous = 0;
      previous -= 1;
    } while (steps[previous]?.isPassing);
    const target = steps[previous];
    if (!target) return save({ mission: null, step: null });
    // The same as the "Cancel" button of the window: nothing is sent.
    if (step.id.startsWith("check") || step.id === "confirm") {
      if (!target.id.startsWith("check")) openWindow()?.dispatchEvent(new Event("cancel", { cancelable: true }));
    }
    if (target.page && !isUnder(target.page, pathname)) void navigate(target.page);
    move(previous, true);
  };
  const goOn = () => {
    forgetSignals();
    move(index + 1);
  };
  const { other } = step;
  return (
    <Bubble
      container={container} target={view.target} screen={view.screen} find={find}
      title={`Mission ${number}`} share={index / steps.length} language={language}
      text={view.isOffline ? `${WORDS.offline[language]} ${view.text[language]}` : view.text[language]}
      onLanguage={(next) => save({ language: next })}
      onBack={goBack}
      onLater={() => save({ status: "waiting" })}
      onQuit={() => save({ status: "closed" })}
    >
      {view.state === "away" && step.page && (
        <button type="button" ref={forward} onClick={() => void navigate(step.page ?? "/")}>{WORDS.comeBack[language]}</button>
      )}
      {view.isOut && <button type="button" className="secondary" onClick={showTarget}>{WORDS.show[language]}</button>}
      {view.hasOther && other && (
        <button
          type="button" className="secondary"
          onClick={() => {
            if (other.mission) return onStart(other.mission);
            forgetSignals();
            move(steps.findIndex(({ id }) => id === other.step));
          }}
        >
          {other.label[language]}
        </button>
      )}
      {view.canContinue && <button type="button" ref={forward} aria-describedby="guide-text" onClick={goOn}>{WORDS.next[language]}</button>}
    </Bubble>
  );
}

/** The guide of the whole application. Shows nothing to an account that never met it. */
export function Guide() {
  const { can } = useAuth();
  const { setIsOpen: openAssistant } = useAssistant();
  const { progress, save, win } = useGuide();
  const [won, setWon] = useState<MissionId | null>(null);
  const current = progress?.mission ?? null;
  const start = useCallback((mission: MissionId) => {
    forgetSignals();
    // Its panel would hide the buttons of the page.
    openAssistant(false);
    setWon(null);
    save({ status: "active", mission, step: null });
  }, [openAssistant, save]);
  const finish = useCallback(() => {
    if (!current) return;
    win(current);
    openAssistant(false);
    setWon(current);
  }, [current, win, openAssistant]);

  // Room to bring the lowest elements of a page next to the bubble.
  const isPlaying = progress?.status === "active" && current !== null;
  useEffect(() => {
    document.documentElement.classList.toggle("guide-on", isPlaying);
    return () => document.documentElement.classList.remove("guide-on");
  }, [isPlaying]);

  if (progress?.status !== "active") return null;
  const missions = allowedMissions(can);
  const medal = won && missionOf(won);
  if (medal) {
    return (
      <MedalScreen
        mission={medal} progress={progress} missions={missions} onStart={start} onMap={() => setWon(null)}
        onExplore={() => {
          setWon(null);
          save({ status: "waiting" });
        }}
      />
    );
  }
  const number = missions.findIndex(({ id }) => id === current) + 1;
  const mission = missions[number - 1];
  if (!mission) {
    return (
      <MissionMap
        progress={progress} missions={missions} onStart={start}
        onLanguage={(language) => save({ language })} onLater={() => save({ status: "waiting" })}
        onQuit={() => save({ status: "closed" })}
      />
    );
  }
  return <Play key={mission.id} mission={mission} number={number} progress={progress} save={save} onStart={start} onWin={finish} />;
}
