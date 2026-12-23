import { Check, Flame, Gift, Medal, Snowflake } from "lucide-react";
import type { CSSProperties } from "react";
import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Panel } from "../../lib/ui";
import { money } from "../portfolio/format";
import { useAcademyChange, type Claim, type DayState, type Rewards, type Streak } from "./api";
import { count, LEVEL_LOOKS } from "./topics";

const DAY_LABEL: Record<DayState, string> = {
  done: "completed", frozen: "saved by a freeze", missed: "missed", today: "not completed yet", future: "to come",
};

export function StreakPanel({ streak }: { streak: Streak }) {
  return (
    <Panel
      title="Learning streak"
      actions={<span className={`badge ${streak.is_done_today ? "badge-good" : "badge-warn"}`}>{streak.is_done_today ? "Completed today" : "Not completed today"}</span>}
    >
      <div className="streak">
        <span className={streak.current > 0 ? "flame flame-on" : "flame"}><Flame size={34} aria-hidden="true" /></span>
        <div><strong>{count(streak.current, "day")}</strong><small>Best: {count(streak.longest, "day")}</small></div>
        <span className="freezes" title="A freeze saves your streak when you miss a day."><Snowflake size={16} aria-hidden="true" /> {count(streak.freezes, "freeze")} left</span>
      </div>
      <ol className="week">
        {streak.week.map(({ day, state }) => {
          const name = new Date(`${day}T12:00:00`).toLocaleDateString("en-GB", { weekday: "short" });
          return (
            <li key={day} className={`day-${state}`}>
              <span aria-hidden="true">{state === "done" ? <Check size={15} /> : state === "frozen" ? <Snowflake size={14} /> : null}</span>
              {name}<span className="hidden">: {DAY_LABEL[state]}</span>
            </li>
          );
        })}
      </ol>
      <p className="muted message">
        {streak.is_done_today ? "Come back tomorrow to keep it going." : "Finish a lesson or pass a quiz today to keep it going."}{" "}
        {streak.next_bonus_days !== null && `${count(streak.next_bonus_days, "day")} in a row earn ${streak.next_bonus_points} points.`}
      </p>
    </Panel>
  );
}

function ClaimState({ claim }: { claim: Claim }) {
  if (claim.status === "pending") {
    return <p className="notice message" role="status"><strong>Waiting for approval.</strong> An administrator checks your request, then {money(claim.amount)} reach your demo card.</p>;
  }
  if (claim.status === "paid") {
    return <p className="message message-good" role="status">{money(claim.amount)} of promotional credit are on your <Link to="/card">demo card</Link>.</p>;
  }
  return <p className="message message-bad" role="status">Your last request was refused. You can ask again.</p>;
}

export function PrizeTracker({ rewards }: { rewards: Rewards }) {
  const ask = useAcademyChange<Claim>();
  const { points, goal, prize, claim } = rewards;
  const isReady = points >= goal;
  const canAsk = claim === null || claim.status === "refused";
  const share = Math.min(1, points / goal);
  return (
    <Panel title={`${money(prize).replace(".00", "")} card reward`} actions={<span className="badge">Demo / promotional</span>}>
      <p className="prize-points"><strong>{points.toLocaleString("en-US")}</strong> of {goal.toLocaleString("en-US")} points</p>
      <div className="milestones" role="img" aria-label={`${Math.round(share * 100)}% of the way`}>
        <span style={{ width: `${share * 100}%` }} />
        {[0.25, 0.5, 0.75, 1].map((step) => (
          <i key={step} className={share >= step ? "is-reached" : undefined} style={{ left: `${step * 100}%` }}>{step === 1 ? <Gift size={13} /> : ""}</i>
        ))}
      </div>
      <ul className="earn">
        <li><b>+20</b> video watched</li><li><b>+30</b> its quiz passed</li><li><b>+50</b> course quiz passed</li><li><b>+50 to +200</b> streaks</li>
      </ul>
      {claim && <ClaimState claim={claim} />}
      <FormMessage error={ask.error} />
      {canAsk && (
        <div className="actions">
          <button type="button" className="pill" disabled={!isReady || ask.isPending} onClick={() => ask.mutate({ path: "/rewards/claims" })}>Claim to card</button>
          {!isReady && <span className="muted message">{(goal - points).toLocaleString("en-US")} points to go</span>}
        </div>
      )}
      <p className="muted message caption">Not real money. An administrator approves each request, and the credit stays inside the platform.</p>
    </Panel>
  );
}

/** Hexagonal badge of a level. */
export function LevelBadge({ level, size = 84 }: { level: number; size?: number }) {
  const Icon = LEVEL_LOOKS[level]?.icon ?? Medal;
  return (
    <span className="hexagon" style={{ "--size": `${size}px` } as CSSProperties} aria-hidden="true">
      <svg viewBox="0 0 100 100">
        <path className="hexagon-edge" d="M50 3 91 26.500v47L50 97 9 73.500v-47Z" />
        <path className="hexagon-face" d="M50 13 82 31.500v37L50 87 18 68.500v-37Z" />
      </svg>
      <Icon size={size * 0.36} strokeWidth={1.7} />
    </span>
  );
}

/** Part of the way from the start of a level to the next one. */
export function levelProgress({ points, levels }: Rewards, number: number): number {
  const from = levels[number]?.points ?? 0;
  const to = levels[number + 1]?.points;
  if (to === undefined) return points >= from ? 1 : 0;
  return Math.max(0, Math.min(1, (points - from) / (to - from)));
}

export function Roadmap({ rewards }: { rewards: Rewards }) {
  return (
    <ol className="roadmap" aria-label="Levels">
      {rewards.levels.map((level) => {
        const isCurrent = level.number === rewards.level;
        const share = levelProgress(rewards, level.number);
        return (
          <li key={level.number} className={`level level-${level.number}${isCurrent ? " level-current" : ""}${level.is_reached ? "" : " level-locked"}`} aria-current={isCurrent ? "step" : undefined}>
            <span className="level-tag">Lv.{level.number}</span>
            <article>
              {isCurrent && <span className="level-now">Current level</span>}
              <LevelBadge level={level.number} />
              <h3>{level.name}</h3>
              <p>{LEVEL_LOOKS[level.number]?.text}</p>
              <div className="level-bar" role="img" aria-label={`${Math.round(share * 100)}% of this level`}><span style={{ width: `${share * 100}%` }} /></div>
              <ul>
                <li><Gift size={15} aria-hidden="true" /> {level.points === 0 ? "Open from the start" : `From ${level.points.toLocaleString("en-US")} points`}</li>
                <li><Medal size={15} aria-hidden="true" /> {level.is_reached ? "Badge and card tier unlocked" : "Unlocks a badge and a card tier"}</li>
              </ul>
            </article>
          </li>
        );
      })}
    </ol>
  );
}
