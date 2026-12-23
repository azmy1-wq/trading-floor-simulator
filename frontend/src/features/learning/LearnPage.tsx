import { Flame } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Loading, Page, Panel } from "../../lib/ui";
import { percent } from "../portfolio/format";
import { useRewards } from "../academy/api";
import { count } from "../academy/topics";
import { LEVELS, TOPICS, useProgress, type CourseSummary, type Progress } from "./api";

export function LearnFrame({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <Page title={title} description={description}>{children}</Page>
  );
}

export function Bar({ label, done, total }: { label: string; done: number; total: number }) {
  return (
    <div className="exposure">
      <span>{label}</span>
      <span className="number">{done.toLocaleString("en-US")} of {total.toLocaleString("en-US")}</span>
      <span className="bar" aria-hidden="true"><span style={{ width: `${total > 0 ? (done / total) * 100 : 0}%` }} /></span>
    </div>
  );
}

export function ProgressBars({ progress }: { progress: Progress }) {
  return (
    <>
      <Bar label="Lessons finished" done={progress.lessons_done} total={progress.lessons} />
      <Bar label="Quizzes passed" done={progress.quizzes_passed} total={progress.quizzes} />
      <Bar label="Exercises passed" done={progress.exercises_passed} total={progress.exercises} />
    </>
  );
}

/** Panel of the dashboard. */
export function LearningPanel() {
  const { data, error, isPending } = useProgress();
  const rewards = useRewards();
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  const next = data.courses.find(({ id }) => id === data.progress.next_course_id);
  return (
    <>
      {rewards.data && (
        <>
          <p className="message">
            <Flame size={16} className="streak-mark" aria-hidden="true" /> <strong>{count(rewards.data.streak.current, "day")}</strong> in a row.{" "}
            {rewards.data.streak.is_done_today ? "Completed today." : "Nothing finished today yet."}
          </p>
          <Bar label="Points towards the demo reward" done={rewards.data.points} total={rewards.data.goal} />
        </>
      )}
      <ProgressBars progress={data.progress} />
      <p>{next ? <>Continue with <Link to={`/learn/courses/${next.id}`}>{next.title}</Link></> : "Every course is finished."}</p>
    </>
  );
}

function CourseCard({ course, isNext }: { course: CourseSummary; isNext: boolean }) {
  return (
    <article className="card" aria-label={course.title}>
      <h2><Link to={`/learn/courses/${course.id}`}>{course.title}</Link></h2>
      <p className="muted">{TOPICS[course.topic]}, {LEVELS[course.level].toLowerCase()}</p>
      <p>{course.summary}</p>
      <Bar label="Lessons" done={course.lessons_done} total={course.lessons} />
      <p>
        {course.has_quiz && (
          <span className={`badge ${course.quiz_passed ? "badge-good" : ""}`}>
            Quiz{course.quiz_score === null ? "" : ` ${percent(course.quiz_score, 0)}`}{course.quiz_passed ? ", passed" : ""}
          </span>
        )}{" "}
        {course.has_exercise && (
          <span className={`badge ${course.exercise_passed ? "badge-good" : ""}`}>
            Exercise{course.exercise_passed ? ", passed" : ""}
          </span>
        )}{" "}
        {isNext && <span className="badge badge-warn">Your next course</span>}
      </p>
    </article>
  );
}

export function LearnPage() {
  const { data, error, isPending } = useProgress();
  return (
    <LearnFrame title="Courses" description="Short lessons about markets and each type of asset, with a quiz and sometimes an exercise with virtual money.">
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && (
        <>
          <Panel title="Your progress"><ProgressBars progress={data.progress} /></Panel>
          <div className="cards">
            {data.courses.map((course) => (
              <CourseCard key={course.id} course={course} isNext={course.id === data.progress.next_course_id} />
            ))}
          </div>
        </>
      )}
    </LearnFrame>
  );
}
