import { Link } from "react-router";
import { FormMessage, text } from "../../lib/forms";
import { Failure, Loading } from "../../lib/ui";
import { useAcademyChange, useVideoLines, type VideoLine } from "../academy/api";
import { topicOf } from "../academy/topics";
import { ContentFrame } from "./ContentPage";

function Line({ line }: { line: VideoLine }) {
  const save = useAcademyChange("PUT");
  return (
    <tr>
      <th scope="row"><Link to={`/learn/videos/${line.id}`}>{line.title}</Link><small className="muted video-topic">{topicOf(line.category)?.name}</small></th>
      <td>
        <form
          className="inline"
          onSubmit={(event) => {
            event.preventDefault();
            const form = new FormData(event.currentTarget);
            const body = { video_url: text(form, "video_url").trim() || null, is_published: form.has("is_published") };
            save.mutate({ path: `/admin/academy/lessons/${line.id}`, body });
          }}
        >
          <input
            className="headline" type="url" name="video_url" maxLength={500} aria-label={`Video of ${line.title}`}
            placeholder="https://www.youtube.com/watch?v=…" defaultValue={line.video_url ?? ""}
          />
          <label className="check"><input type="checkbox" name="is_published" defaultChecked={line.is_published} /> Published</label>
          <button type="submit" className="secondary" aria-label={`Save ${line.title}`} disabled={save.isPending}>Save</button>
          <FormMessage error={save.error} success={save.isSuccess && "Saved."} />
        </form>
      </td>
    </tr>
  );
}

export function VideoLessonsPage() {
  const { data, error, isPending, refetch } = useVideoLines();
  return (
    <ContentFrame title="Video lessons">
      <p>Paste a YouTube or Vimeo link, or the https address of an .mp4 or .webm file. Without a video, the text of the lesson plays as slides.</p>
      {isPending && <Loading />}
      {!data && <Failure error={error} onRetry={() => void refetch()} />}
      {data && (
        <div className="scroll">
          <table>
            <thead><tr><th scope="col">Lesson</th><th scope="col">Video</th></tr></thead>
            <tbody>{data.map((line) => <Line key={line.id} line={line} />)}</tbody>
          </table>
        </div>
      )}
    </ContentFrame>
  );
}
