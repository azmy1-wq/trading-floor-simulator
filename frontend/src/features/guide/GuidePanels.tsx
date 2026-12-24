/** Where the guide appears inside the ordinary pages: dashboard, help and profile. */
import { Panel } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { useGuide } from "./api";
import { Medal, Toro, Trader } from "./art";
import { medalsText } from "./MissionMap";
import { allowedMissions, missionOf } from "./missions";
import { TRADERS, WORDS } from "./words";
import "../../styles/guide.css";

/** After "Later", or proposed to an account that knows the markets. */
export function GuideCard() {
  const { can } = useAuth();
  const { progress, save } = useGuide();
  if (progress?.status !== "waiting") return null;
  const { language, medals } = progress;
  const mission = progress.mission && missionOf(progress.mission);
  return (
    <section className="panel guide-card" lang={language} aria-label={WORDS.guide[language]}>
      <Toro />
      <div>
        <h2>{(mission ? WORDS.resumeTitle : WORDS.offerTitle)[language]}</h2>
        <p>{mission ? mission.title[language] : `${WORDS.offer[language]} ${medalsText(medals.length, allowedMissions(can).length, language)}`}</p>
      </div>
      <div className="actions">
        <button type="button" onClick={() => save({ status: "active" })}>{(mission ? WORDS.resume : WORDS.seeMissions)[language]}</button>
        <button type="button" className="ghost" onClick={() => save({ status: "closed" })}>{WORDS.hide[language]}</button>
      </div>
    </section>
  );
}

export function GuideHelp() {
  const { isPending, save } = useGuide();
  return (
    <Panel title="Interactive guide" className="span-12">
      <p className="message" lang="fr">Toro t’accompagne sur les vraies pages, avec des missions de quelques minutes.</p>
      <div className="actions">
        <button type="button" lang="fr" disabled={isPending} onClick={() => save({ status: "active", mission: null, step: null })}>Refaire le guide</button>
        <span className="muted">Do the guide again, in French or in English.</span>
      </div>
    </Panel>
  );
}

/** The trader and the medals of the user. Nothing for an account that never met the guide. */
export function GuideProfile() {
  const { can } = useAuth();
  const { progress } = useGuide();
  if (!progress) return null;
  const { medals, trader } = progress;
  return (
    <Panel title="Your trader and medals">
      <div className="guide-profile">
        <Trader name={trader} />
        <p className="message"><strong>{TRADERS.find(({ id }) => id === trader)?.name.en}</strong><br />{medalsText(medals.length, allowedMissions(can).length, "en")}</p>
      </div>
      {medals.length > 0 && <ul className="guide-medals">{medals.map((id) => <li key={id}><Medal />{missionOf(id)?.medal.en}</li>)}</ul>}
    </Panel>
  );
}
