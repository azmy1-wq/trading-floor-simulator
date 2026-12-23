import { useState } from "react";
import { Link, useParams } from "react-router";
import { FormMessage, text } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { Markdown } from "../../lib/markdown";
import { percent } from "../portfolio/format";
import { rememberPortfolio } from "../portfolio/PortfolioGate";
import {
  LEVELS, RULES, TOPICS, useCourse, useLearningChange, type Course, type Exercise, type QuizResult, type RuleResult,
} from "./api";
import { LearnFrame } from "./LearnPage";
import { WidgetCard } from "./Widgets";

function Lessons({ lessons }: { lessons: Course["lesson_list"] }) {
  // Opens on the first unfinished lesson, then follows the reader.
  const [index, setIndex] = useState(() => Math.max(0, lessons.findIndex(({ is_done }) => !is_done)));
  const finish = useLearningChange();
  const lesson = lessons[Math.min(index, lessons.length - 1)];
  if (!lesson) return null;
  const isLast = index >= lessons.length - 1;
  return (
    <>
      <div className="actions" role="group" aria-label="Lessons">
        {lessons.map(({ id, title, is_done }, position) => (
          <button key={id} type="button" className="secondary" aria-pressed={position === index} onClick={() => setIndex(position)}>
            {position + 1}. {title}{is_done && " ✓"}
          </button>
        ))}
      </div>
      <article className="card lesson">
        <h2>{lesson.title}</h2>
        <Markdown text={lesson.content} />
        {lesson.widget && <WidgetCard key={lesson.id} name={lesson.widget} />}
        <FormMessage error={finish.error} />
        <div className="actions">
          {lesson.is_done && isLast ? <span className="message-good">Lesson finished</span> : (
            <button
              type="button" disabled={finish.isPending}
              onClick={() => {
                const next = () => { if (!isLast) setIndex(index + 1); };
                if (lesson.is_done) next();
                else finish.mutate({ path: `/learning/lessons/${lesson.id}/finish` }, { onSuccess: next });
              }}
            >
              {lesson.is_done ? "Next lesson" : isLast ? "I have finished this lesson" : "Finished, next lesson"}
            </button>
          )}
        </div>
      </article>
    </>
  );
}

function Quiz({ course }: { course: Course }) {
  const answer = useLearningChange<QuizResult>();
  const [attempt, setAttempt] = useState(0);
  const result = answer.data;
  const again = () => {
    answer.reset();
    setAttempt(attempt + 1);
  };
  return (
    <>
      <h2>Quiz</h2>
      <p className="muted">
        {percent(course.pass_score, 0)} of right answers are needed. You can try again as often as you like: the best score
        counts.{course.quiz_score !== null && ` Your best score: ${percent(course.quiz_score, 0)}.`}
      </p>
      <form
        key={attempt} className="wide-form"
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const answers = Object.fromEntries(course.questions.map(({ id }) => [id, Number(text(form, String(id)))]));
          answer.mutate({ path: `/learning/courses/${course.id}/quiz`, body: { answers } });
        }}
      >
        {course.questions.map((question, number) => {
          const mark = result?.results.find(({ question_id }) => question_id === question.id);
          return (
            <fieldset key={question.id} className="card" disabled={result !== undefined}>
              <legend>{number + 1}. {question.question}</legend>
              {question.options.map((option, index) => (
                <label key={option} className="option">
                  <input type="radio" name={String(question.id)} value={index} required />
                  <span>
                    {option}
                    {mark?.correct === index && <strong className="message-good"> ✓ Right answer</strong>}
                    {mark?.chosen === index && mark.correct !== index && <strong className="message-bad"> ✗ Your answer</strong>}
                  </span>
                </label>
              ))}
              {mark && <p>{mark.explanation}</p>}
            </fieldset>
          );
        })}
        <FormMessage error={answer.error} />
        {!result && <button type="submit" disabled={answer.isPending}>Check my answers</button>}
      </form>
      {result && (
        <>
          <p role="status">
            <span className={`badge ${result.passed ? "badge-good" : "badge-bad"}`}>{result.passed ? "Passed" : "Not passed"}</span>{" "}
            {percent(result.score, 0)} of right answers.
          </p>
          <button type="button" className="secondary" onClick={again}>Try again</button>
        </>
      )}
    </>
  );
}

function Rules({ exercise, results }: { exercise: Exercise; results?: RuleResult[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Rule</th>
            <th scope="col">Needed</th>
            {results && <th scope="col" className="number">Your portfolio</th>}
            {results && <th scope="col">Result</th>}
          </tr>
        </thead>
        <tbody>
          {exercise.rules.map(({ name, level }) => {
            const rule = RULES[name];
            const mark = results?.find((result) => result.name === name);
            return (
              <tr key={name}>
                <th scope="row">{rule?.label ?? name}</th>
                <td>{level === null ? "All of them" : `${rule?.needs} ${rule?.show(level) ?? level}`}</td>
                {results && <td className="number">{mark?.value == null ? "n/a" : rule?.show(mark.value) ?? mark.value}</td>}
                {results && (
                  <td><span className={`badge ${mark?.met ? "badge-good" : "badge-bad"}`}>{mark?.met ? "Met" : "Not met"}</span></td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ExerciseCard({ exercise, isPassed }: { exercise: Exercise; isPassed: boolean }) {
  const start = useLearningChange<{ portfolio_id: number }>();
  const check = useLearningChange<{ passed: boolean; results: RuleResult[] }>();
  const abandon = useLearningChange();
  const path = `/learning/exercises/${exercise.id}`;
  const portfolio = exercise.portfolio_id;
  const isBusy = start.isPending || check.isPending || abandon.isPending;
  return (
    <>
      <h2>Exercise: {exercise.title} {isPassed && <span className="badge badge-good">Passed</span>}</h2>
      <p>{exercise.instructions}</p>
      <Rules exercise={exercise} results={check.data?.results} />
      <FormMessage
        error={start.error ?? check.error ?? abandon.error}
        success={check.data?.passed && "Well done: every rule is met. The portfolio of the exercise is now closed."}
      />
      {portfolio === null ? (
        <button
          type="button" className="spaced" disabled={isBusy}
          onClick={() => {
            check.reset();
            start.mutate({ path: `${path}/start` }, { onSuccess: ({ portfolio_id }) => rememberPortfolio(portfolio_id) });
          }}
        >
          {isPassed ? "Do it again" : "Start the exercise"}
        </button>
      ) : (
        <>
          <p>
            Your exercise portfolio is open. Buy on the{" "}
            <Link to="/trade" onClick={() => rememberPortfolio(portfolio)}>Trading</Link> page: the order form shows “Exercise:{" "}
            {exercise.title}” as the portfolio. Your positions are on the <Link to="/portfolio" onClick={() => rememberPortfolio(portfolio)}>Portfolio</Link> page.
          </p>
          <div className="actions">
            <button type="button" disabled={isBusy} onClick={() => check.mutate({ path: `${path}/check` })}>Check my work</button>
            <button type="button" className="secondary" disabled={isBusy} onClick={() => abandon.mutate({ path: `${path}/abandon` })}>
              Give up
            </button>
          </div>
        </>
      )}
    </>
  );
}

export function CoursePage() {
  const id = Number(useParams().id);
  const { data, error, isPending } = useCourse(id);
  return (
    <LearnFrame title={data?.title ?? "Course"} description={data && `${TOPICS[data.topic]}, ${LEVELS[data.level].toLowerCase()}. ${data.summary}`}>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && (
        <div key={data.id} className="panel">
          <Lessons lessons={data.lesson_list} />
          {data.questions.length > 0 && <Quiz course={data} />}
          {data.exercise && <ExerciseCard exercise={data.exercise} isPassed={data.exercise_passed} />}
        </div>
      )}
    </LearnFrame>
  );
}
