import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate } from "react-router";
import { Logo } from "../../layout/Logo";
import { api } from "../../lib/api";
import { Field, FormMessage } from "../../lib/forms";
import { Failure, Loading } from "../../lib/ui";
import type { ExperienceLevel, Profile } from "../auth/api";
import { useAuth } from "../auth/AuthContext";
import { Bell } from "../gate/Bell";
import { ringBell } from "../gate/sound";
import type { Language, TraderName } from "../guide/api";
import { Safe, Trader } from "../guide/art";
import { LanguageSwitch } from "../guide/LanguageSwitch";
import { isCalm } from "../guide/screen";
import { LEVEL_WORDS, TRADERS, WORDS } from "../guide/words";
import "../../styles/gate.css";
import "../../styles/guide.css";

interface Limits {
  smallest: number;
  largest: number;
  default: number;
}

const PROPOSED = [1_000, 10_000, 100_000, 1_000_000];
/** From the first strike of the bell to the next screen. */
const OPENING_MS = 1_200;
const COUNT_MS = 900;

const dollars = (value: number) => `$${Math.round(value).toLocaleString("en-US")}`;

export function OnboardingPage() {
  const { user, updateUser } = useAuth();
  const limits = useQuery({ queryKey: ["onboarding"], queryFn: () => api<Limits>("/onboarding"), enabled: Boolean(user) });
  if (user === undefined) return <main className="onboarding"><Loading label="Restoring your session…" /></main>;
  if (user === null) return <Navigate to="/sign-in" replace />;
  if (user.is_onboarded) return <Navigate to="/" replace />;
  if (limits.data) return <FirstLaunch user={user} limits={limits.data} onDone={updateUser} />;
  return (
    <main className="onboarding">
      <Logo />
      {limits.isPending && <Loading />}
      <Failure error={limits.error} onRetry={() => void limits.refetch()} />
    </main>
  );
}

function TitleScreen({ language, onNext }: { language: Language; onNext: () => void }) {
  const [isRinging, setIsRinging] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <div className="guide-title">
      <h1>{WORDS[isRinging ? "opening" : "ring"][language]}</h1>
      <Bell
        isRinging={isRinging} label={WORDS.ring[language]}
        onRing={() => {
          setIsRinging(true);
          void ringBell();
          timer.current = setTimeout(onNext, OPENING_MS);
        }}
      />
      <p>{isRinging ? "" : WORDS.start[language]}</p>
    </div>
  );
}

/** The amount goes up while the coins appear. */
function useCount(target: number, isOn: boolean) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (!isOn || isCalm()) return;
    const start = performance.now();
    const timer = setInterval(() => {
      const share = Math.min(1, (performance.now() - start) / COUNT_MS);
      setShown(share);
      if (share === 1) clearInterval(timer);
    }, 30);
    return () => clearInterval(timer);
  }, [isOn]);
  return isOn ? target * (isCalm() ? 1 : shown) : 0;
}

function FirstLaunch({ user, limits, onDone }: { user: Profile; limits: Limits; onDone: (user: Profile) => void }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [screen, setScreen] = useState<"title" | "trader" | "safe">("title");
  const [language, setLanguage] = useState<Language>("fr");
  const [trader, setTrader] = useState<TraderName>("fox");
  const [level, setLevel] = useState<ExperienceLevel>("beginner");
  const [isOpen, setIsOpen] = useState(false);
  const [isChanging, setIsChanging] = useState(false);
  const [capital, setCapital] = useState(String(limits.default));
  const amount = Number(capital);
  const isAllowed = amount >= limits.smallest && amount <= limits.largest;
  const shown = useCount(amount, isOpen);
  const title = useRef<HTMLHeadingElement>(null);
  // The new screen is read from its start.
  useEffect(() => title.current?.focus(), [screen]);
  const save = useMutation({
    mutationFn: () =>
      api<Profile>("/onboarding", {
        method: "POST",
        body: { full_name: user.full_name, experience_level: level, interests: [], starting_capital: capital, language, trader },
      }),
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ["portfolios"] });
      onDone(saved);
      void navigate("/dashboard", { replace: true });
    },
  });

  return (
    <main className="gate guide-first" lang={language}>
      <header className="gate-top"><Logo /><LanguageSwitch value={language} onChange={setLanguage} /></header>
      {screen === "title" && <TitleScreen language={language} onNext={() => setScreen("trader")} />}
      {screen === "trader" && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            setScreen("safe");
          }}
        >
          <h1 ref={title} tabIndex={-1}>{WORDS.chooseTrader[language]}</h1>
          <fieldset className="guide-traders">
            <legend className="hidden">{WORDS.chooseTrader[language]}</legend>
            {TRADERS.map(({ id, name }) => (
              <label key={id}>
                <input type="radio" name="trader" value={id} checked={trader === id} onChange={() => setTrader(id)} />
                <Trader name={id} />{name[language]}
              </label>
            ))}
          </fieldset>
          <fieldset className="tiles">
            <legend>{WORDS.level[language]}</legend>
            {LEVEL_WORDS.map(({ id, name, detail }) => (
              <label key={id} className="tile">
                <input type="radio" name="level" value={id} checked={level === id} onChange={() => setLevel(id)} />
                <span><strong>{name[language]}</strong><span>{detail[language]}</span></span>
              </label>
            ))}
          </fieldset>
          <button type="submit" className="guide-go">{WORDS.next[language]}</button>
        </form>
      )}
      {screen === "safe" && (
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            if (!isOpen) setIsOpen(true);
            else if (isAllowed) save.mutate();
          }}
        >
          <h1 ref={title} tabIndex={-1}>{WORDS[isOpen ? "yourMoney" : "openSafe"][language]}</h1>
          <button type="button" className={isOpen ? "guide-safe is-open" : "guide-safe"} aria-label={WORDS.openSafe[language]} disabled={isOpen} onClick={() => setIsOpen(true)}>
            <Safe isOpen={isOpen} />
          </button>
          <p className="guide-amount" aria-hidden="true">{dollars(shown)}</p>
          <p role="status">{isOpen && <span className="hidden">{dollars(amount)}. </span>}{WORDS.noRisk[language]}</p>
          {isOpen && !isChanging && <button type="button" className="link" onClick={() => setIsChanging(true)}>{WORDS.changeAmount[language]}</button>}
          {isChanging && (
            <>
              <Field
                label={language === "fr" ? "Argent virtuel (USD)" : "Virtual money (USD)"} type="number" inputMode="decimal" step="any"
                min={limits.smallest} max={limits.largest} value={capital} onChange={(event) => setCapital(event.target.value)}
                error={isAllowed ? undefined : language === "fr"
                  ? `Choisis entre ${dollars(limits.smallest)} et ${dollars(limits.largest)}.`
                  : `Choose between ${dollars(limits.smallest)} and ${dollars(limits.largest)}.`}
              />
              <div className="actions">
                {PROPOSED.filter((value) => value >= limits.smallest && value <= limits.largest).map((value) => (
                  <button key={value} type="button" className="secondary" aria-pressed={amount === value} onClick={() => setCapital(String(value))}>{dollars(value)}</button>
                ))}
              </div>
            </>
          )}
          <FormMessage error={save.error} />
          <button type="submit" className="guide-go" disabled={save.isPending}>
            {WORDS[save.isPending ? "preparing" : isOpen ? "take" : "open"][language]}
          </button>
          <button type="button" className="ghost" onClick={() => setScreen("trader")}>{WORDS.back[language]}</button>
        </form>
      )}
    </main>
  );
}
