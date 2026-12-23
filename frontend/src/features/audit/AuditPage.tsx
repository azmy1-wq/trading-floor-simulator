import { useInfiniteQuery } from "@tanstack/react-query";
import { moment } from "../../lib/dates";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { Loading, Page } from "../../lib/ui";

interface Entry {
  id: number;
  created_at: string;
  username: string | null;
  action: string;
  entity_type: string;
  entity_name: string | null;
  before_data: Record<string, unknown> | null;
  after_data: Record<string, unknown> | null;
}

const ACTIONS: Record<string, string> = {
  "agent.created": "Created a trading agent",
  "agent.running": "Started a trading agent",
  "agent.settings_changed": "Changed the settings of a trading agent",
  "agent.stopped": "Stopped a trading agent",
  "asset.updated": "Showed or hid an asset",
  "auth.password_changed": "Changed the password",
  "auth.password_reset": "Chose a new password from an email",
  "auth.reset_requested": "Asked for a new password",
  "auth.sign_in_blocked": "Sign-in blocked after repeated failures",
  "auth.sign_in_failed": "Sign-in failed",
  "auth.signed_in": "Signed in",
  "auth.signed_out": "Signed out",
  "auth.token_reused": "Session ended: old token used twice",
  "card.revealed": "Showed the number of a demo card",
  "card.updated": "Changed the settings of a demo card",
  "challenge.changed": "Changed a challenge",
  "challenge.created": "Created a challenge",
  "course.changed": "Changed a course",
  "course.created": "Created a course",
  "data.import_requested": "Started a data import",
  "market.replay_controlled": "Controlled the market replay",
  "model.version_activated": "Chose the version of a model",
  "models.training_requested": "Started a training of the models",
  "news.updated": "Showed or hid an article",
  "order.placed": "Sent an order",
  "parameter.updated": "Changed a parameter",
  "portfolio.created": "Created a portfolio",
  "portfolio.deposit": "Added virtual money",
  "portfolio.reset": "Reset a portfolio",
  "recommendation.accepted": "Accepted a recommendation",
  "result.deleted": "Deleted a saved simulation",
  "reward.claimed": "Asked for the demo reward",
  "reward.paid": "Accepted a demo reward",
  "reward.refused": "Refused a demo reward",
  "role.permissions_changed": "Changed the permissions of a role",
  "scenario.changed": "Changed a scenario",
  "scenario.created": "Created a scenario",
  "scenario.deleted": "Deleted a scenario",
  "scenario.updated": "Changed a scenario",
  "user.onboarded": "Finished the first questions",
  "user.registered": "Created an account",
  "user.updated": "Changed an account",
  "video_lesson.changed": "Changed a video lesson",
};
const PAGE = 50;

function show(value: unknown): string {
  if (Array.isArray(value)) return value.map(show).join(", ") || "none";
  if (value !== null && typeof value === "object") return `(${describe(value as Record<string, unknown>)})`;
  return String(value);
}

function describe(data: Record<string, unknown> | null): string {
  return Object.entries(data ?? {}).map(([key, value]) => `${key}: ${show(value)}`).join("; ");
}

function author(entry: Entry): string {
  if (entry.username) return entry.username;
  return entry.after_data?.source === "command line" ? "Command line" : "Not signed in";
}

export function AuditPage() {
  const audit = useInfiniteQuery({
    queryKey: ["audit"],
    queryFn: ({ pageParam }) =>
      api<Entry[]>(`/audit?limit=${PAGE}${pageParam ? `&before_id=${pageParam}` : ""}`),
    initialPageParam: 0,
    getNextPageParam: (last) => (last.length === PAGE ? last.at(-1)?.id : undefined),
  });

  return (
    <Page title="Audit log" description="Important operations, newest first. Entries cannot be changed or deleted.">
      {audit.isPending && <Loading />}
      <FormMessage error={audit.error} />
      {audit.data && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Author</th>
                <th scope="col">Operation</th>
                <th scope="col">Account</th>
                <th scope="col">Before</th>
                <th scope="col">After</th>
              </tr>
            </thead>
            <tbody>
              {audit.data.pages.flat().map((entry) => (
                <tr key={entry.id}>
                  <td className="nowrap">{moment(entry.created_at)}</td>
                  <td>{author(entry)}</td>
                  <td>{ACTIONS[entry.action] ?? entry.action}</td>
                  <td>{entry.entity_name}</td>
                  <td>{describe(entry.before_data)}</td>
                  <td>{describe(entry.after_data)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {audit.hasNextPage && (
        <button type="button" className="secondary" disabled={audit.isFetching} onClick={() => audit.fetchNextPage()}>
          Load older entries
        </button>
      )}
    </Page>
  );
}
