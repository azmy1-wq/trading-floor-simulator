import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../lib/api";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { SUPERVISION, usePage, type Kind, type Result } from "./api";
import { moment, Pager, SupervisionFrame } from "./Common";

const KINDS: Record<Kind, string> = {
  strategy: "Strategy test",
  stress: "Bank stress test",
  quote: "Insurance premium",
  scenario: "Market scenario",
  recommendation: "Recommendation",
};

function DeleteButton({ result }: { result: Result }) {
  const queryClient = useQueryClient();
  const [asked, setAsked] = useState(false);
  const remove = useMutation({
    mutationFn: () => api<unknown>(`/admin/supervision/results/${result.kind}/${result.id}`, { method: "DELETE" }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: SUPERVISION }),
  });
  const name = `${KINDS[result.kind].toLowerCase()} ${result.id}`;
  if (result.kind === "recommendation") return null;
  if (!asked) {
    return <button type="button" className="secondary" aria-label={`Delete ${name}`} onClick={() => setAsked(true)}>Delete</button>;
  }
  return (
    <>
      <div className="actions">
        <button type="button" disabled={remove.isPending} aria-label={`Confirm: delete ${name}`} onClick={() => remove.mutate()}>Confirm</button>
        <button type="button" className="secondary" onClick={() => setAsked(false)}>Keep</button>
      </div>
      <FormMessage error={remove.error} />
    </>
  );
}

export function ResultsPage() {
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("");
  const [offset, setOffset] = useState(0);
  const { data, error, isPending } = usePage<Result>("results", { search, kind }, offset);
  return (
    <SupervisionFrame>
      <p className="muted">
        Every simulation saved by the users, newest first. A deletion is final and recorded in the audit trail. Recommendations
        stay, because the orders of a portfolio can come from them.
      </p>
      <div className="row">
        <label className="field">
          <span>Search by username</span>
          <input type="search" value={search} onChange={(event) => { setSearch(event.target.value); setOffset(0); }} />
        </label>
        <label className="field">
          <span>Type</span>
          <select value={kind} onChange={(event) => { setKind(event.target.value); setOffset(0); }}>
            <option value="">All</option>
            {Object.entries(KINDS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </div>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data && (
        <>
          <div className="scroll spaced">
            <table>
              <thead>
                <tr>
                  <th scope="col">Date</th>
                  <th scope="col">User</th>
                  <th scope="col">Type</th>
                  <th scope="col">Simulation</th>
                  <th scope="col">Result</th>
                  <th scope="col">Delete</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((result) => (
                  <tr key={`${result.kind}-${result.id}`}>
                    <td className="nowrap">{moment(result.created_at)}</td>
                    <td>{result.username}</td>
                    <td>{KINDS[result.kind]}</td>
                    <th scope="row">{result.title}</th>
                    <td className="news-cell">
                      {result.summary}
                      <details>
                        <summary>Details</summary>
                        <ul>{result.details.map(({ label, value }, index) => <li key={index}>{label}: {value}</li>)}</ul>
                      </details>
                    </td>
                    <td><DeleteButton result={result} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager total={data.total} offset={offset} onMove={setOffset} />
        </>
      )}
    </SupervisionFrame>
  );
}
