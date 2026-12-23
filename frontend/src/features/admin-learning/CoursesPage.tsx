import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../lib/api";
import { Field, FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { LEARNING, LEVELS, RULES, TOPICS, useLearningChange, type Level, type Rule, type Topic, type Widget } from "../learning/api";
import { WIDGET_NAMES } from "../learning/Widgets";
import { Area, ContentFrame } from "./ContentPage";

interface Lesson { id: number | null; title: string; content: string; widget: Widget | null }
interface Question { id: number | null; question: string; options: string[]; correct_option: number; explanation: string }
interface Draft {
  id?: number;
  title: string;
  summary: string;
  level: Level;
  topic: Topic;
  is_published: boolean;
  lessons: Lesson[];
  questions: Question[];
  exercise: { title: string; instructions: string; rules: Rule[] } | null;
}

const LESSON: Lesson = { id: null, title: "", content: "", widget: null };
const QUESTION: Question = { id: null, question: "", options: ["", ""], correct_option: 0, explanation: "" };
const COURSE: Draft = {
  title: "", summary: "", level: "beginner", topic: "trading", is_published: false,
  lessons: [LESSON], questions: [], exercise: null,
};
/** Shares are typed in percent. */
const isShare = (name: string) => name === "min_invested" || name.startsWith("max_");

function replace<T>(items: T[], index: number, change: Partial<T>): T[] {
  return items.map((item, position) => (position === index ? { ...item, ...change } : item));
}
const without = <T,>(items: T[], index: number): T[] => items.filter((_, position) => position !== index);

function Lessons({ lessons, onChange }: { lessons: Lesson[]; onChange: (lessons: Lesson[]) => void }) {
  return (
    <>
      <h3>Lessons</h3>
      {lessons.map((lesson, index) => (
        <fieldset key={index} className="card">
          <legend>Lesson {index + 1}</legend>
          <Field label="Title" required maxLength={200} value={lesson.title} onChange={(event) => onChange(replace(lessons, index, { title: event.target.value }))} />
          <Area
            label="Text" rows={8} value={lesson.content} onChange={(content) => onChange(replace(lessons, index, { content }))}
            hint="An empty line starts a paragraph. A line that starts with “- ” is a list. **bold**, and [link](/market) for a page of the application."
          />
          <label className="field">
            <span>Calculator under the text</span>
            <select value={lesson.widget ?? ""} onChange={(event) => onChange(replace(lessons, index, { widget: (event.target.value || null) as Widget | null }))}>
              <option value="">None</option>
              {WIDGET_NAMES.map(({ name, title }) => <option key={name} value={name}>{title}</option>)}
            </select>
          </label>
          {lessons.length > 1 && (
            <button type="button" className="secondary spaced" onClick={() => onChange(without(lessons, index))}>Remove lesson {index + 1}</button>
          )}
        </fieldset>
      ))}
      <button type="button" className="secondary" onClick={() => onChange([...lessons, LESSON])}>Add a lesson</button>
    </>
  );
}

function Questions({ questions, onChange }: { questions: Question[]; onChange: (questions: Question[]) => void }) {
  return (
    <>
      <h3>Quiz</h3>
      {questions.length === 0 && <p>No question: this course has no quiz.</p>}
      {questions.map((item, index) => (
        <fieldset key={index} className="card">
          <legend>Question {index + 1}</legend>
          <Area label="Question" rows={2} value={item.question} onChange={(question) => onChange(replace(questions, index, { question }))} />
          {item.options.map((option, number) => (
            <div key={number} className="row spaced">
              <input
                type="radio" name={`right-${index}`} checked={item.correct_option === number}
                aria-label={`Answer ${number + 1} of question ${index + 1} is right`}
                onChange={() => onChange(replace(questions, index, { correct_option: number }))}
              />
              <input
                className="grow" required maxLength={200} value={option} aria-label={`Answer ${number + 1} of question ${index + 1}`}
                onChange={(event) => onChange(replace(questions, index, {
                  options: item.options.map((other, position) => (position === number ? event.target.value : other)),
                }))}
              />
            </div>
          ))}
          <p className="muted">Mark the right answer.</p>
          <Area label="Explanation, shown after the answer" rows={2} value={item.explanation} onChange={(explanation) => onChange(replace(questions, index, { explanation }))} />
          <div className="actions">
            {item.options.length < 6 && (
              <button type="button" className="secondary" onClick={() => onChange(replace(questions, index, { options: [...item.options, ""] }))}>Add an answer</button>
            )}
            {item.options.length > 2 && (
              <button
                type="button" className="secondary"
                onClick={() => onChange(replace(questions, index, {
                  options: item.options.slice(0, -1), correct_option: Math.min(item.correct_option, item.options.length - 2),
                }))}
              >
                Remove the last answer
              </button>
            )}
            <button type="button" className="secondary" onClick={() => onChange(without(questions, index))}>Remove question {index + 1}</button>
          </div>
        </fieldset>
      ))}
      <button type="button" className="secondary" onClick={() => onChange([...questions, QUESTION])}>Add a question</button>
    </>
  );
}

function ExerciseForm({ exercise, onChange }: Pick<Draft, "exercise"> & { onChange: (exercise: Draft["exercise"]) => void }) {
  const unused = Object.keys(RULES).filter((name) => !exercise?.rules.some((rule) => rule.name === name));
  const first = (name: string): Rule => ({ name, level: name === "all_protected" ? null : isShare(name) ? 0.25 : 1 });
  return (
    <>
      <h3>Exercise</h3>
      {exercise ? (
        <fieldset className="card">
          <legend>Done in a separate portfolio, and graded from it</legend>
          <Field label="Title" required maxLength={100} value={exercise.title} onChange={(event) => onChange({ ...exercise, title: event.target.value })} />
          <Area label="Instructions" value={exercise.instructions} onChange={(instructions) => onChange({ ...exercise, instructions })} />
          {exercise.rules.map((rule, index) => {
            const scale = isShare(rule.name) ? 100 : 1;
            return (
              <div key={rule.name} className="row spaced">
                <span className="grow">{RULES[rule.name]?.label}: {rule.level === null ? "all of them" : RULES[rule.name]?.needs.toLowerCase()}</span>
                {rule.level !== null && (
                  <input
                    className="size" type="number" required min={scale === 100 ? 0.1 : 1} max={100} step={scale === 100 ? 0.1 : 1}
                    aria-label={`${RULES[rule.name]?.label}${scale === 100 ? " (%)" : ""}`} value={Number((rule.level * scale).toFixed(4)) || ""}
                    onChange={(event) => onChange({ ...exercise, rules: replace(exercise.rules, index, { level: (event.target.valueAsNumber || 0) / scale }) })}
                  />
                )}
                {scale === 100 && "%"}
                {exercise.rules.length > 1 && (
                  <button type="button" className="secondary" onClick={() => onChange({ ...exercise, rules: without(exercise.rules, index) })}>Remove</button>
                )}
              </div>
            );
          })}
          <div className="actions">
            {unused.map((name) => (
              <button key={name} type="button" className="secondary" onClick={() => onChange({ ...exercise, rules: [...exercise.rules, first(name)] })}>
                Add: {RULES[name]?.label}
              </button>
            ))}
          </div>
          <button type="button" className="secondary" onClick={() => onChange(null)}>Remove the exercise</button>
        </fieldset>
      ) : (
        <button type="button" className="secondary" onClick={() => onChange({ title: "", instructions: "", rules: [first("min_positions")] })}>
          Add an exercise
        </button>
      )}
    </>
  );
}

function CourseForm({ start, onDone }: { start: Draft; onDone: () => void }) {
  const [draft, setDraft] = useState(start);
  const save = useLearningChange<Draft>(start.id === undefined ? "POST" : "PUT");
  const change = (part: Partial<Draft>) => setDraft({ ...draft, ...part });
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(
          { path: `/admin/learning/courses${start.id === undefined ? "" : `/${start.id}`}`, body: draft },
          { onSuccess: onDone },
        );
      }}
    >
      <Field label="Title" required maxLength={200} value={draft.title} onChange={(event) => change({ title: event.target.value })} />
      <Area label="Summary" rows={2} value={draft.summary} onChange={(summary) => change({ summary })} />
      <div className="row">
        <label className="field">
          <span>Level</span>
          <select value={draft.level} onChange={(event) => change({ level: event.target.value as Level })}>
            {Object.entries(LEVELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Topic</span>
          <select value={draft.topic} onChange={(event) => change({ topic: event.target.value as Topic })}>
            {Object.entries(TOPICS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label><input type="checkbox" checked={draft.is_published} onChange={(event) => change({ is_published: event.target.checked })} /> Visible to users</label>
      </div>
      <Lessons lessons={draft.lessons} onChange={(lessons) => change({ lessons })} />
      <Questions questions={draft.questions} onChange={(questions) => change({ questions })} />
      <ExerciseForm exercise={draft.exercise} onChange={(exercise) => change({ exercise })} />
      <FormMessage error={save.error} />
      <div className="actions">
        <button type="submit" disabled={save.isPending}>Save the course</button>
        <button type="button" className="secondary" onClick={onDone}>Cancel</button>
      </div>
    </form>
  );
}

function EditCourse({ id, onDone }: { id: number; onDone: () => void }) {
  // Read once: a later refresh must not erase what is being typed.
  const { data, error, isPending } = useQuery({
    queryKey: ["edited-course", id], queryFn: () => api<Draft>(`/admin/learning/courses/${id}`), gcTime: 0, staleTime: Infinity,
  });
  if (isPending) return <Loading />;
  return data ? <CourseForm start={data} onDone={onDone} /> : <FormMessage error={error} />;
}

type Line = Pick<Draft, "title" | "level" | "topic" | "is_published"> & { id: number };

export function CoursesPage() {
  const [edited, setEdited] = useState<number | "new" | null>(null);
  const { data, error, isPending } = useQuery({
    queryKey: [...LEARNING, "admin-courses"], queryFn: () => api<Line[]>("/admin/learning/courses"),
  });
  const close = () => setEdited(null);
  return (
    <ContentFrame title="Courses">
      {edited !== null ? (
        <>
          <h2>{edited === "new" ? "New course" : "Change a course"}</h2>
          {edited === "new" ? <CourseForm start={COURSE} onDone={close} /> : <EditCourse key={edited} id={edited} onDone={close} />}
        </>
      ) : (
        <>
          <button type="button" onClick={() => setEdited("new")}>New course</button>
          {isPending && <Loading />}
          <FormMessage error={error} />
          {data && (
            <div className="scroll spaced">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Course</th>
                    <th scope="col">Topic</th>
                    <th scope="col">Level</th>
                    <th scope="col">Visible</th>
                    <th scope="col">Change</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((course) => (
                    <tr key={course.id}>
                      <th scope="row">{course.title}</th>
                      <td>{TOPICS[course.topic]}</td>
                      <td>{LEVELS[course.level]}</td>
                      <td>{course.is_published ? "Yes" : "No"}</td>
                      <td>
                        <button type="button" className="secondary" aria-label={`Change ${course.title}`} onClick={() => setEdited(course.id)}>Change</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </ContentFrame>
  );
}
