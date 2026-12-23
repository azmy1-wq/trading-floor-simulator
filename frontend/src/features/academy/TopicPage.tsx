import { Check, ChevronRight, CirclePlay } from "lucide-react";
import { Link, useParams } from "react-router";
import { Empty, Failure, Loading } from "../../lib/ui";
import { useLessons } from "./api";
import { ReadingFrame, RewardSide } from "./Library";
import { count, LESSON_LEVELS, topicOf } from "./topics";
import "../../styles/learn.css";

export function TopicPage() {
  const topic = topicOf(useParams().topic);
  const { data, error, isPending, refetch } = useLessons();
  const lessons = data?.filter(({ category }) => category === topic?.id) ?? [];
  const parts = LESSON_LEVELS.map((level) => ({ ...level, lessons: lessons.filter((lesson) => lesson.level === level.id) })).filter((part) => part.lessons.length > 0);
  if (!topic) return <Empty title="This topic does not exist" action={<Link className="button secondary" to="/learn">Back to the Learn hub</Link>} />;
  const Icon = topic.icon;
  const [first, last] = [parts[0], parts.at(-1)];
  return (
    <ReadingFrame>
      <nav className="crumbs" aria-label="You are here"><Link to="/learn">Learn</Link><ChevronRight size={14} aria-hidden="true" /><span>{topic.name}</span></nav>
      <header className="topic-head">
        <div>
          <h1>{topic.name}</h1>
          <p>{topic.summary}</p>
          {first && last && (
            <div className="outline-pills">
              <span>{count(lessons.length, "lesson")}</span>
              <span>{first === last ? first.label : `${first.label} to ${last.label.toLowerCase()}`}</span>
            </div>
          )}
        </div>
        <span className="topic-art" aria-hidden="true"><Icon size={92} strokeWidth={1.1} /></span>
      </header>
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && (
        <div className="with-side">
          <section aria-label="Learning path">
            <h2>Learning path</h2>
            {parts.map((part, index) => (
              <details key={part.id} className="path-part" open>
                <summary>Part {index + 1}: {part.label}<small>{count(part.lessons.length, "lesson")}</small></summary>
                <ol>
                  {part.lessons.map((lesson) => (
                    <li key={lesson.id}>
                      {lesson.is_complete ? <Check size={18} className="up" aria-label="Completed" /> : <CirclePlay size={18} aria-hidden="true" />}
                      <Link to={`/learn/videos/${lesson.id}`}>{lesson.title}</Link>
                      <small>{lesson.minutes} min</small>
                    </li>
                  ))}
                </ol>
              </details>
            ))}
          </section>
          <RewardSide />
        </div>
      )}
    </ReadingFrame>
  );
}
