import { Check, ChevronRight, Clock, Moon, Sun } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Segments } from "../../lib/ui";
import { money } from "../portfolio/format";
import { useRewards, type LessonSummary } from "./api";
import { LevelBadge, levelProgress } from "./Rewards";
import { LESSON_LEVELS, topicOf } from "./topics";

const STYLE = "learn-style";

/** Reading pages are light, as in a magazine. The reader can choose dark ones, on this browser. */
export function ReadingFrame({ children }: { children: ReactNode }) {
  const [isDark, setIsDark] = useState(() => localStorage.getItem(STYLE) === "dark");
  return (
    <div className={isDark ? "reading reading-dark" : "reading"}>
      <button
        type="button" className="secondary pill small reading-style"
        onClick={() => {
          localStorage.setItem(STYLE, isDark ? "light" : "dark");
          setIsDark(!isDark);
        }}
      >
        {isDark ? <Sun size={15} /> : <Moon size={15} />} {isDark ? "Light pages" : "Dark pages"}
      </button>
      {children}
    </div>
  );
}

export function LessonCard({ lesson }: { lesson: LessonSummary }) {
  const topic = topicOf(lesson.category);
  const Icon = topic?.icon ?? Clock;
  return (
    <article className="lesson-card" aria-label={lesson.title}>
      <span className="lesson-art" aria-hidden="true"><Icon size={34} strokeWidth={1.5} /></span>
      <div>
        <h3><Link to={`/learn/videos/${lesson.id}`}>{lesson.title}</Link></h3>
        <p>{lesson.summary}</p>
        <small>
          {topic?.name}, {LESSON_LEVELS.find(({ id }) => id === lesson.level)?.label.toLowerCase()}, {lesson.minutes} min
          {lesson.is_complete ? <span className="badge badge-good"><Check size={12} /> Completed</span> : lesson.is_watched && <span className="badge badge-warn">Quiz left</span>}
        </small>
      </div>
    </article>
  );
}

/** Next to the lessons: the reward, and the way to it. */
export function RewardSide() {
  const { data } = useRewards();
  if (!data) return null;
  const canClaim = data.points >= data.goal && (data.claim === null || data.claim.status === "refused");
  const label = canClaim ? "Claim your reward" : data.claim ? "See your reward" : `${data.points.toLocaleString("en-US")} of ${data.goal.toLocaleString("en-US")} points`;
  return (
    <aside className="reward-side" aria-label="Your reward">
      <div className="silver">
        <span>Learn and earn up to</span>
        <strong>{money(data.prize).replace(".00", "")}</strong>
        <small>Demo / promotional card credit</small>
      </div>
      <div className="between"><h3>Your roadmap</h3><Link to="/learn#roadmap">View all <ChevronRight size={14} /></Link></div>
      <ul>
        {data.levels.map((level) => (
          <li key={level.number} className={`level-${level.number}${level.is_reached ? "" : " level-locked"}`}>
            <LevelBadge level={level.number} size={38} />
            <span><strong>{level.name}</strong><small>Lv.{level.number}{level.number === data.level ? `, ${Math.round(levelProgress(data, level.number) * 100)}% done` : ""}</small></span>
          </li>
        ))}
      </ul>
      <Link className="button pill block" to="/learn#reward">{label}</Link>
    </aside>
  );
}

export function LevelFilter({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return <Segments label="Level" value={value} onChange={onChange} options={[{ id: "all", label: "All levels" }, ...LESSON_LEVELS]} />;
}
