import { useState } from "react";
import { Field, FormMessage, text } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { moment, useChallenges, useLearningChange, type Challenge } from "../learning/api";
import { STATUS } from "../learning/ChallengesPage";
import { ContentFrame } from "./ContentPage";

/** Value of a date and time field, in the time zone of the browser. */
function local(date: Date): string {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
const DAY = 24 * 60 * 60 * 1000;

function ChallengeForm({ start, onDone }: { start?: Challenge; onDone: () => void }) {
  const save = useLearningChange<Challenge>(start ? "PUT" : "POST");
  const [now] = useState(() => Date.now());
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const instant = (name: string) => new Date(text(form, name)).toISOString();
        const body = {
          title: text(form, "title"), description: text(form, "description"),
          starts_at: instant("starts_at"), ends_at: instant("ends_at"),
        };
        save.mutate({ path: `/admin/challenges${start ? `/${start.id}` : ""}`, body }, { onSuccess: onDone });
      }}
    >
      <Field label="Title" name="title" required maxLength={80} defaultValue={start?.title} />
      <Field
        label="Description" name="description" required maxLength={2000}
        defaultValue={start?.description ?? "Everybody starts with the same virtual money. The best return wins."}
      />
      <div className="row">
        <Field label="Start" name="starts_at" type="datetime-local" required defaultValue={local(new Date(start?.starts_at ?? now))} />
        <Field label="End" name="ends_at" type="datetime-local" required defaultValue={local(new Date(start?.ends_at ?? now + 7 * DAY))} />
      </div>
      <p className="muted">These are real dates, not those of the simulated market. An end in the past closes a challenge at once.</p>
      <FormMessage error={save.error} />
      <div className="actions">
        <button type="submit" disabled={save.isPending}>Save the challenge</button>
        <button type="button" className="secondary" onClick={onDone}>Cancel</button>
      </div>
    </form>
  );
}

export function ManageChallengesPage() {
  const [edited, setEdited] = useState<Challenge | "new" | null>(null);
  const { data, error, isPending } = useChallenges();
  if (edited) {
    return (
      <ContentFrame title="Challenges">
        <h2>{edited === "new" ? "New challenge" : `Change “${edited.title}”`}</h2>
        <ChallengeForm start={edited === "new" ? undefined : edited} onDone={() => setEdited(null)} />
      </ContentFrame>
    );
  }
  return (
    <ContentFrame title="Challenges">
      <button type="button" onClick={() => setEdited("new")}>New challenge</button>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && data.length > 0 && (
        <div className="scroll spaced">
          <table>
            <thead>
              <tr>
                <th scope="col">Challenge</th>
                <th scope="col">Start</th>
                <th scope="col">End</th>
                <th scope="col">Participants</th>
                <th scope="col">Status</th>
                <th scope="col">Change</th>
              </tr>
            </thead>
            <tbody>
              {data.map((challenge) => (
                <tr key={challenge.id}>
                  <th scope="row">{challenge.title}</th>
                  <td className="nowrap">{moment(challenge.starts_at)}</td>
                  <td className="nowrap">{moment(challenge.ends_at)}</td>
                  <td>{challenge.participants}</td>
                  <td>{STATUS[challenge.status].label}</td>
                  <td>
                    {challenge.status !== "finished" && (
                      <button type="button" className="secondary" aria-label={`Change ${challenge.title}`} onClick={() => setEdited(challenge)}>Change</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </ContentFrame>
  );
}
