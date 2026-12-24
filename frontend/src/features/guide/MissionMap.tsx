import { Check } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import type { Language, Progress } from "./api";
import { Medal, Toro, Trader } from "./art";
import { LanguageSwitch } from "./LanguageSwitch";
import { ZONES, type Mission, type MissionId } from "./missions";
import { WORDS } from "./words";

/** A page of the game, over the whole application. Escape means "later". */
function GameScreen({ title, language, onClose, children }: { title: string; language: Language; onClose: () => void; children: ReactNode }) {
  const element = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = element.current;
    // The browser used by the tests has no modal windows.
    if (dialog?.showModal) dialog.showModal();
    else dialog?.setAttribute("open", "");
  }, []);
  return (
    <dialog
      ref={element} className="guide-screen" aria-label={title} lang={language}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div>{children}</div>
    </dialog>
  );
}

export const medalsText = (count: number, total: number, language: Language) =>
  language === "fr" ? `${count} médaille${count > 1 ? "s" : ""} sur ${total}.` : `${count} of ${total} medals.`;

export function MissionMap({ progress, missions, onStart, onLanguage, onLater, onQuit }: {
  progress: Progress;
  missions: Mission[];
  onStart: (mission: MissionId) => void;
  onLanguage: (language: Language) => void;
  onLater: () => void;
  onQuit: () => void;
}) {
  const { language, medals, trader } = progress;
  const next = missions.find(({ id }) => !medals.includes(id));
  const won = missions.filter(({ id }) => medals.includes(id)).length;
  const zones = [...new Set(missions.map(({ zone }) => zone))];
  return (
    <GameScreen title={WORDS.map[language]} language={language} onClose={onLater}>
      <div className="guide-bar">
        <LanguageSwitch value={language} onChange={onLanguage} />
        <button type="button" className="ghost" onClick={onLater}>{WORDS.later[language]}</button>
        <button type="button" className="ghost" onClick={onQuit}>{WORDS.quit[language]}</button>
      </div>
      <header className="guide-map-title">
        <Trader name={trader} />
        <div>
          <h1>{WORDS.map[language]}</h1>
          <p>{medalsText(won, missions.length, language)} {next ? WORDS.order[language] : WORDS.allDone[language]}</p>
        </div>
      </header>
      <div className="guide-zones">
        {zones.map((zone) => (
          <section key={zone} aria-label={ZONES[zone][language]}>
            <h2>{ZONES[zone][language]}</h2>
            <ul>
              {missions.map(({ id, title, zone: home }, index) => home === zone && (
                <li key={id}>
                  <button type="button" className={medals.includes(id) ? "is-won" : id === next?.id ? "is-next" : undefined} onClick={() => onStart(id)}>
                    <i>{medals.includes(id) ? <Check size={20} aria-hidden="true" /> : index + 1}</i>
                    <span>{title[language]}{medals.includes(id) && <span className="hidden"> ({WORDS.won[language]})</span>}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      {next && (
        <button type="button" className="guide-go" autoFocus onClick={() => onStart(next.id)}>
          {WORDS.play[language]}{language === "fr" ? " : " : ": "}{next.title[language]}
        </button>
      )}
    </GameScreen>
  );
}

const CONFETTI = Array.from({ length: 26 }, (_, index) => index);

export function MedalScreen({ mission, progress, missions, onStart, onMap, onExplore }: {
  mission: Mission;
  progress: Progress;
  missions: Mission[];
  onStart: (mission: MissionId) => void;
  onMap: () => void;
  onExplore: () => void;
}) {
  const { language, trader } = progress;
  const isFirst = mission.id === "buy";
  const canLearn = missions.some(({ id }) => id === "lesson");
  return (
    <GameScreen title={WORDS.success[language]} language={language} onClose={onMap}>
      {CONFETTI.map((index) => <i key={index} className="guide-confetti" aria-hidden="true" />)}
      <h1>{WORDS.success[language]}</h1>
      <div className="guide-podium"><Trader name={trader} /><Medal className="guide-medal" /><Toro /></div>
      <p className="guide-prize">{language === "fr" ? `Médaille « ${mission.medal.fr} »` : `Medal “${mission.medal.en}”`}</p>
      <p>{mission.result[language]}</p>
      <div className="guide-choices">
        {isFirst ? (
          <>
            <button type="button" className="guide-go" autoFocus onClick={() => onStart("sell")}>{WORDS.sell[language]}</button>
            {canLearn && <button type="button" className="secondary large" onClick={() => onStart("lesson")}>{WORDS.lesson[language]}</button>}
          </>
        ) : <button type="button" className="guide-go" autoFocus onClick={onMap}>{WORDS.toMap[language]}</button>}
        <button type="button" className="secondary large" onClick={onExplore}>{WORDS.explore[language]}</button>
      </div>
    </GameScreen>
  );
}
