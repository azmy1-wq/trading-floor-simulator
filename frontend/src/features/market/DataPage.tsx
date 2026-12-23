import { moment } from "../../lib/dates";
import { FormMessage } from "../../lib/forms";
import { ConfirmButton, Loading, Page, Panel } from "../../lib/ui";
import { useDataCommand, useDataStatus, type DataStatus } from "./api";
import { ClockBanner, formatDate, Source } from "./format";

const STATES = { queued: "Waiting", running: "In progress", done: "Finished", failed: "Failed" };

/** Counts how many downloads gave real, kept or simulated data. */
function summarise({ error, result }: DataStatus["jobs"][number]): string {
  if (error) return error;
  if (!result) return "";
  const counts: Record<string, number> = {};
  for (const part of [result.prices, result.economy, result.fundamentals]) {
    for (const source of Object.values((part ?? {}) as Record<string, string>)) {
      const label = source === "simulated" ? "simulated" : source === "kept" ? "kept as they were" : "downloaded";
      counts[label] = (counts[label] ?? 0) + 1;
    }
  }
  const lists = Object.entries(counts).map(([label, count]) => `${count} ${label}`);
  return `Data sets: ${lists.join(", ")}. New articles: ${String(result.articles ?? 0)}.`;
}

const duration = (seconds: number) => {
  const minutes = Math.round(seconds / 60);
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
};

export function DataPage() {
  const { data, error, isPending } = useDataStatus();
  const command = useDataCommand();

  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;

  const importing = data.jobs.some(({ status }) => status === "queued" || status === "running");
  const replay = (action: "pause" | "resume" | "restart") =>
    command.mutate({ path: "/replay", method: "POST", body: { action } });
  return (
    <Page title="Market data" description="Data is imported automatically once a day. Changes are recorded in the audit log.">
      {!data.worker_alive && (
        <p className="notice">The worker is not running: prices do not move and imports wait.</p>
      )}
      <FormMessage error={command.error ?? error} />

      <Panel title="Market replay">
        {data.clock ? (
          <>
            <ClockBanner clock={data.clock} />
            <div className="actions">
              {data.clock.status === "running" && (
                <button type="button" disabled={command.isPending} onClick={() => replay("pause")}>Pause</button>
              )}
              {data.clock.status === "paused" && (
                <button type="button" disabled={command.isPending} onClick={() => replay("resume")}>Resume</button>
              )}
              <ConfirmButton
                label="Restart" name="Restart from the first day" question="Restart the market from its first day?"
                disabled={command.isPending} onConfirm={() => replay("restart")}
              >
                Everyone keeps their positions and cash, but they are valued at the prices of the first day, and the performance
                curves start again.
              </ConfirmButton>
            </div>
          </>
        ) : (
          <p>Starts after the first import.</p>
        )}
        {data.clock && data.clock.status !== "finished" && (
          <p className="muted">
            {data.days_left} market days left before the end of the stored prices, about {duration(data.seconds_left)} while the
            application runs.
          </p>
        )}
      </Panel>

      <Panel
        title="Imports"
        actions={
          <button type="button" disabled={importing || command.isPending} onClick={() => command.mutate({ path: "/import", method: "POST" })}>
            {importing ? "Import in progress…" : "Import now"}
          </button>
        }
      >
        <div className="scroll spaced">
          <table>
            <thead>
              <tr>
                <th scope="col">Requested</th>
                <th scope="col">State</th>
                <th scope="col">Result</th>
              </tr>
            </thead>
            <tbody>
              {data.jobs.map((job) => (
                <tr key={job.id}>
                  <td className="nowrap">{moment(job.created_at)}</td>
                  <td>{STATES[job.status]}</td>
                  <td>{summarise(job)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

      </Panel>
      <Panel title="Assets">
        <p className="muted">
          An asset that is not shown leaves the lists of users and the next training of the AI models. Start it with “Train
          again” on the Model monitoring page.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Symbol</th>
                <th scope="col">Name</th>
                <th scope="col">Source</th>
                <th scope="col" className="number">Days</th>
                <th scope="col">Period</th>
                <th scope="col">Shown</th>
              </tr>
            </thead>
            <tbody>
              {data.assets.map((asset) => (
                <tr key={asset.id}>
                  <th scope="row">{asset.symbol}</th>
                  <td>{asset.name}</td>
                  <td><Source value={asset.source} /></td>
                  <td className="number">{asset.days.toLocaleString("en-US")}</td>
                  <td className="nowrap">
                    {asset.first_date && asset.last_date && `${formatDate(asset.first_date)} to ${formatDate(asset.last_date)}`}
                  </td>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Show ${asset.symbol}`}
                      checked={asset.is_active}
                      disabled={command.isPending}
                      onChange={(event) =>
                        command.mutate({
                          path: `/assets/${asset.id}`, method: "PATCH", body: { is_active: event.target.checked },
                        })
                      }
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </Page>
  );
}
