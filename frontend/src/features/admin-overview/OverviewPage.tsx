import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Loading, Panel, Stats } from "../../lib/ui";
import { formatDate } from "../market/format";
import { useOverview, type Overview } from "./api";
import { moment, SupervisionFrame } from "./Common";
import { DayChart } from "./DayChart";

const ACTIVITIES: Record<string, string> = {
  orders: "Orders carried out",
  refused_orders: "Orders refused by the risk check",
  strategy_tests: "Strategy tests",
  stress_tests: "Bank stress tests",
  quotes: "Insurance premiums calculated",
  recommendations: "Recommendations asked for",
  lessons: "Lessons finished",
  quizzes_passed: "Quizzes passed",
  scenarios: "Market scenarios finished",
  challenges: "Entries in challenges",
};

const TASKS: Record<string, string> = {
  "market.import": "Import of prices, accounts and news",
  "ml.update": "Update of the AI models",
  "insurance.import": "Import of the insurance contracts",
};

function State({ label, ok, detail }: { label: string; ok: boolean; detail: string }) {
  return (
    <tr>
      <th scope="row">{label}</th>
      <td><span className={`badge ${ok ? "badge-good" : "badge-warn"}`}>{ok ? "Good" : "To check"}</span></td>
      <td>{detail}</td>
    </tr>
  );
}

function Platform({ platform }: { platform: Overview["platform"] }) {
  const real = platform.assets - platform.simulated_assets;
  return (
    <>
      <Panel title="State of the platform">
        <div className="scroll">
          <table>
            <thead>
              <tr><th scope="col">Part</th><th scope="col">State</th><th scope="col">Detail</th></tr>
            </thead>
            <tbody>
              <State
                label="Worker" ok={platform.worker_is_running}
                detail={platform.worker_is_running ? "Moves the market and runs the long tasks" : "Stopped: the market no longer moves"}
              />
              <State
                label="Simulated market" ok={platform.market_date !== null}
                detail={platform.market_date ? `Now on ${formatDate(platform.market_date)}` : "Waiting for the first import"}
              />
              <State
                label="Prices" ok={platform.simulated_assets === 0}
                detail={`${real} of ${platform.assets} assets have real prices`}
              />
              <State
                label="Long tasks" ok={platform.failed_jobs_this_week === 0}
                detail={`${platform.waiting_jobs} in progress, ${platform.failed_jobs_this_week} failed in the last 7 days`}
              />
              <tr>
                <th scope="row">Database</th>
                <td />
                <td>{(platform.database_bytes / 1024 ** 2).toFixed(0)} MB</td>
              </tr>
            </tbody>
          </table>
        </div>

      </Panel>
      <Panel title="Models in use" actions={<Link to="/admin/models">Compare the versions</Link>}>
        {platform.models.length === 0 ? <p>No model is trained yet.</p> : (
          <div className="scroll">
            <table>
              <thead>
                <tr><th scope="col">Model</th><th scope="col">Version</th><th scope="col">Trained</th><th scope="col">Data</th></tr>
              </thead>
              <tbody>
                {platform.models.map((model) => (
                  <tr key={model.name}>
                    <th scope="row">{model.name}</th>
                    <td>{model.version}</td>
                    <td>{moment(model.created_at)}</td>
                    <td>{model.is_synthetic === null ? "None: fixed rules" : model.is_synthetic ? "Simulated" : "Real"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      <Panel title="Last long tasks">
        <div className="scroll">
          <table>
            <thead>
              <tr><th scope="col">Task</th><th scope="col">Asked</th><th scope="col">State</th><th scope="col" className="number">Duration</th><th scope="col">Error</th></tr>
            </thead>
            <tbody>
              {platform.jobs.map((job) => (
                <tr key={job.id}>
                  <th scope="row">{TASKS[job.job_type] ?? job.job_type}</th>
                  <td className="nowrap">{moment(job.created_at)}</td>
                  <td><span className={`badge ${job.status === "failed" ? "badge-bad" : job.status === "done" ? "badge-good" : ""}`}>{job.status}</span></td>
                  <td className="number">{job.seconds === null ? "" : `${job.seconds.toFixed(1)} s`}</td>
                  <td>{job.error}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}

export function OverviewPage() {
  const { data, error, isPending } = useOverview();
  return (
    <SupervisionFrame title="Statistics" description="Accounts, use of each feature, and state of the platform.">
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && (
        <>
          <Stats
            items={[
              { label: "Accounts", value: data.users.total.toLocaleString("en-US"), note: `${data.users.new_this_week} new in the last 7 days` },
              { label: "Active in the last 7 days", value: data.users.seen_this_week.toLocaleString("en-US") },
              { label: "Locked accounts", value: data.users.locked.toLocaleString("en-US") },
            ]}
          />
          <Panel title="Activity of the last 14 days"><DayChart days={data.days} /></Panel>
          <Panel title="Use of each feature">
            <div className="scroll">
              <table>
                <thead>
                  <tr><th scope="col">Action</th><th scope="col" className="number">Last 7 days</th><th scope="col" className="number">Total</th></tr>
                </thead>
                <tbody>
                  {data.activities.map(({ name, total, this_week }) => (
                    <tr key={name}>
                      <th scope="row">{ACTIVITIES[name] ?? name}</th>
                      <td className="number">{this_week}</td>
                      <td className="number">{total}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <Platform platform={data.platform} />
        </>
      )}
    </SupervisionFrame>
  );
}
