import type { ReactNode } from "react";
import { Link, NavLink } from "react-router";
import { FormMessage } from "../../lib/forms";
import { percent } from "../portfolio/format";
import { LEVELS, TOPICS, useProgress, type CourseSummary, type Progress } from "./api";

export function LearnFrame({ children }: { children: ReactNode }) {
  return (
    <section>
      <h1>Learn</h1>
      <nav aria-label="Learn">
        <NavLink to="/learn" end>Courses</NavLink>
        <NavLink to="/learn/scenarios">Market scenarios</NavLink>
        <NavLink to="/learn/challenges">Challenges</NavLink>
      </nav>
      {children}
    </section>
  );
}

export function Bar({ label, done, total }: { label: string; done: number; total: number }) {
  return (
    <div className="exposure">
      <span>{label}</span>
      <span className="number">{done} of {total}</span>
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
  if (isPending) return <p role="status">Loading…</p>;
  if (!data) return <FormMessage error={error} />;
  const next = data.courses.find(({ id }) => id === data.progress.next_course_id);
  return (
    <>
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
    <LearnFrame>
      <p className="muted">
        Short courses about markets and each type of asset. Each one ends with a quiz, and some have an exercise with virtual money.
      </p>
      {isPending && <p role="status">Loading…</p>}
      <FormMessage error={error} />
      {data && (
        <>
          <h2>Your progress</h2>
          <div className="card"><ProgressBars progress={data.progress} /></div>
          <h2>Courses</h2>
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
