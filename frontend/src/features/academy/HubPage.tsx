import { ArrowRight, Trophy, Waypoints } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router";
import { Failure, Loading } from "../../lib/ui";
import { useAssistant } from "../assistant/context";
import { useCard } from "../card/api";
import { VirtualCard } from "../card/VirtualCard";
import { useChallenges, useScenarios } from "../learning/api";
import { STATUS } from "../learning/ChallengesPage";
import { money } from "../portfolio/format";
import { useLessons, useRewards, type Category, type LessonSummary, type Rewards } from "./api";
import { LessonCard, LevelFilter, ReadingFrame, RewardSide } from "./Library";
import { PrizeTracker, Roadmap, StreakPanel } from "./Rewards";
import { count, TOPIC_LIST } from "./topics";
import "../../styles/learn.css";

function Hero({ rewards, next }: { rewards: Rewards; next: LessonSummary | undefined }) {
  const card = useCard();
  const { ask } = useAssistant();
  return (
    <header className="learn-hero">
      <div>
        <h1>Learn to get up to <em>{money(rewards.prize).replace(".00", "")} card reward</em></h1>
        <p>Short lessons, quick quizzes and a daily streak fill your demo card with promotional credit. No real money is involved.</p>
        <div className="actions">
          {next
            ? <Link className="button pill large" data-guide="lesson-start" to={`/learn/videos/${next.id}`}>{rewards.points > 0 ? "Continue learning" : "Start learning"}</Link>
            : <a className="button pill large" href="#reward">See your reward</a>}
          <button type="button" className="secondary pill large" onClick={() => ask("What should I learn first?")}>Ask the assistant</button>
        </div>
        {next && <small>Next: {next.title}, {next.minutes} min</small>}
      </div>
      {card.data && <div className="learn-hero-card" aria-hidden="true"><VirtualCard card={card.data} /></div>}
    </header>
  );
}

function Topics({ lessons }: { lessons: LessonSummary[] }) {
  return (
    <section aria-label="Topics">
      <h2 className="learn-title">Pick a topic</h2>
      <div className="topics">
        {TOPIC_LIST.map(({ id, name, summary, icon: Icon }) => {
          const own = lessons.filter(({ category }) => category === id);
          if (own.length === 0) return null;
          return (
            <Link key={id} className="topic" to={`/learn/topics/${id}`}>
              <span className="topic-icon"><Icon size={24} strokeWidth={1.6} /></span>
              <h3>{name}</h3>
              <p>{summary}</p>
              <span className="topic-foot"><small>{own.filter(({ is_complete }) => is_complete).length} of {count(own.length, "lesson")}</small><span className="topic-go">Open <ArrowRight size={15} /></span></span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}

/** Challenges and market scenarios that exist on the platform. */
function Events() {
  const challenges = useChallenges();
  const scenarios = useScenarios();
  if (challenges.isPending || scenarios.isPending) return <Loading />;
  const open = challenges.data?.filter(({ status }) => status !== "finished") ?? [];
  return (
    <div className="lesson-list">
      <Failure error={challenges.error ?? scenarios.error} />
      {open.map((challenge) => (
        <article key={challenge.id} className="lesson-card" aria-label={challenge.title}>
          <span className="lesson-art" aria-hidden="true"><Trophy size={34} strokeWidth={1.5} /></span>
          <div>
            <h3><Link to={`/learn/challenges/${challenge.id}`}>{challenge.title}</Link></h3>
            <p>{challenge.description}</p>
            <small>Challenge, {count(challenge.participants, "participant")} <span className={`badge ${STATUS[challenge.status].tone}`}>{STATUS[challenge.status].label}</span></small>
          </div>
        </article>
      ))}
      {scenarios.data?.map((scenario) => (
        <article key={scenario.id} className="lesson-card" aria-label={scenario.name}>
          <span className="lesson-art" aria-hidden="true"><Waypoints size={34} strokeWidth={1.5} /></span>
          <div>
            <h3><Link to="/learn/scenarios">{scenario.name}</Link></h3>
            <p>{scenario.description}</p>
            <small>Market scenario, {count(scenario.total_weeks, "week")} {scenario.passed && <span className="badge badge-good">Completed</span>}</small>
          </div>
        </article>
      ))}
    </div>
  );
}

type Filter = "all" | "events" | Category;

function Library({ lessons }: { lessons: LessonSummary[] }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [level, setLevel] = useState("all");
  const shown = lessons.filter((lesson) => (filter === "all" || lesson.category === filter) && (level === "all" || lesson.level === level));
  const pills: { id: Filter; name: string }[] = [{ id: "all", name: "All lessons" }, ...TOPIC_LIST, { id: "events", name: "Events" }];
  return (
    <ReadingFrame>
      <h2 className="reading-title">Lessons and events</h2>
      <p className="muted">{filter === "events" ? "Challenges and market scenarios" : `${count(shown.length, "lesson")}`}</p>
      <div className="pills" role="group" aria-label="Category">
        {pills.map(({ id, name }) => <button key={id} type="button" aria-pressed={filter === id} onClick={() => setFilter(id)}>{name}</button>)}
      </div>
      <div className="with-side">
        <div>
          {filter === "events" ? <Events /> : (
            <>
              <LevelFilter value={level} onChange={setLevel} />
              <div className="lesson-list">{shown.map((lesson) => <LessonCard key={lesson.id} lesson={lesson} />)}</div>
              {shown.length === 0 && <p className="muted">No lesson at this level yet. Choose another one.</p>}
            </>
          )}
        </div>
        <RewardSide />
      </div>
    </ReadingFrame>
  );
}

export function HubPage() {
  const lessons = useLessons();
  const rewards = useRewards();
  const { hash } = useLocation();
  const isReady = Boolean(lessons.data && rewards.data);
  useEffect(() => {
    if (isReady && hash) document.getElementById(hash.slice(1))?.scrollIntoView?.({ block: "start" });
  }, [hash, isReady]);
  if (!lessons.data || !rewards.data) {
    const error = lessons.error ?? rewards.error;
    return error
      ? <Failure error={error} onRetry={() => void Promise.all([lessons.refetch(), rewards.refetch()])} />
      : <div className="panel"><Loading /></div>;
  }
  return (
    <div className="learn">
      <Hero rewards={rewards.data} next={lessons.data.find(({ is_complete }) => !is_complete)} />
      <div className="grid" id="reward">
        <div className="span-6"><StreakPanel streak={rewards.data.streak} /></div>
        <div className="span-6"><PrizeTracker rewards={rewards.data} /></div>
      </div>
      <section id="roadmap">
        <h2 className="learn-title">Your growth roadmap</h2>
        <Roadmap rewards={rewards.data} />
      </section>
      <Topics lessons={lessons.data} />
      <Library lessons={lessons.data} />
    </div>
  );
}
