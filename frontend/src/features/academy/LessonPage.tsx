import { Check, ChevronRight, Sparkles } from "lucide-react";
import { useCallback, useState } from "react";
import { Link, useParams } from "react-router";
import { FormMessage, text } from "../../lib/forms";
import { Failure, Loading } from "../../lib/ui";
import { useAssistant } from "../assistant/context";
import { percent } from "../portfolio/format";
import { useAcademyChange, useLesson, useLessons, type VideoLesson, type VideoQuizResult } from "./api";
import { report } from "../guide/signals";
import { ReadingFrame, RewardSide } from "./Library";
import { Player } from "./Player";
import { LESSON_LEVELS, topicOf } from "./topics";
import "../../styles/learn.css";

function Quiz({ lesson }: { lesson: VideoLesson }) {
  const answer = useAcademyChange<VideoQuizResult>();
  const [attempt, setAttempt] = useState(0);
  const result = answer.data;
  return (
    <section aria-label="Quiz" data-guide="quiz">
      <h2>Quick quiz {lesson.is_passed && <span className="badge badge-good">Passed</span>}</h2>
      <form
        key={attempt} className="wide-form"
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const answers = lesson.questions.map((_, index) => Number(text(form, `question-${index}`)));
          answer.mutate({ path: `/academy/lessons/${lesson.id}/quiz`, body: { answers } }, { onSuccess: () => report("quiz") });
        }}
      >
        {lesson.questions.map(({ question, options }, number) => {
          const mark = result?.results[number];
          return (
            <fieldset key={question} className="card" disabled={result !== undefined}>
              <legend>{number + 1}. {question}</legend>
              {options.map((option, index) => (
                <label key={option} className="option">
                  <input type="radio" name={`question-${number}`} value={index} required />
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
        {!result && <button type="submit" className="pill" disabled={answer.isPending}>Check my answers</button>}
      </form>
      {result && (
        <div className="actions">
          <p role="status" className="message">
            <span className={`badge ${result.passed ? "badge-good" : "badge-bad"}`}>{result.passed ? "Passed" : "Not passed"}</span>{" "}
            {percent(result.score, 0)} of right answers.
          </p>
          <button
            type="button" className="secondary pill"
            onClick={() => {
              answer.reset();
              setAttempt(attempt + 1);
            }}
          >
            Try again
          </button>
        </div>
      )}
    </section>
  );
}

function Lesson({ lesson }: { lesson: VideoLesson }) {
  const { data: all } = useLessons();
  const { mutate, error, isPending } = useAcademyChange();
  const { ask } = useAssistant();
  const topic = topicOf(lesson.category);
  const position = all?.findIndex(({ id }) => id === lesson.id) ?? -1;
  const next = all?.slice(position + 1).find(({ is_complete }) => !is_complete) ?? all?.find(({ id, is_complete }) => id !== lesson.id && !is_complete);
  const { id, is_watched: isWatched } = lesson;
  const finish = useCallback(() => {
    if (!isWatched) mutate({ path: `/academy/lessons/${id}/watched` });
  }, [id, isWatched, mutate]);
  return (
    <>
      <nav className="crumbs" aria-label="You are here">
        <Link to="/learn">Learn</Link><ChevronRight size={14} aria-hidden="true" />
        <Link to={`/learn/topics/${lesson.category}`}>{topic?.name}</Link><ChevronRight size={14} aria-hidden="true" /><span>{lesson.title}</span>
      </nav>
      <div className="with-side">
        <article className="lesson-body">
          <h1>{lesson.title}</h1>
          <p className="muted">{lesson.summary} {LESSON_LEVELS.find((level) => level.id === lesson.level)?.label}, {lesson.minutes} min.</p>
          <Player lesson={lesson} onEnd={finish} />
          <div className="actions">
            {isWatched
              ? <span className="message-good" data-guide="lesson-watched"><Check size={16} aria-hidden="true" /> Lesson watched</span>
              : lesson.video_url && <button type="button" className="pill" data-guide="lesson-seen" disabled={isPending} onClick={finish}>I have watched this video</button>}
            <button type="button" className="secondary pill" onClick={() => ask(`Explain the lesson “${lesson.title}” in simple words.`)}><Sparkles size={16} /> Ask about this lesson</button>
          </div>
          <FormMessage error={error} />
          <section aria-label="Key takeaways" className="takeaways">
            <h2>Key takeaways</h2>
            <ul>{lesson.takeaways.map((item) => <li key={item}>{item}</li>)}</ul>
          </section>
          <details className="path-part">
            <summary>Transcript</summary>
            <div>{lesson.transcript.split(/\n\s*\n/).map((paragraph) => <p key={paragraph}>{paragraph}</p>)}</div>
          </details>
          <Quiz lesson={lesson} />
          {next && <p><Link className="button pill" to={`/learn/videos/${next.id}`}>Next lesson: {next.title}</Link></p>}
        </article>
        <RewardSide />
      </div>
    </>
  );
}

export function LessonPage() {
  const { data, error, isPending, refetch } = useLesson(Number(useParams().id));
  return (
    <ReadingFrame>
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && <Lesson key={data.id} lesson={data} />}
    </ReadingFrame>
  );
}
