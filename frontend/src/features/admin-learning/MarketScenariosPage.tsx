import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../lib/api";
import { Field, FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { ASSET_LIST, ASSETS, LEARNING, useLearningChange, type Week } from "../learning/api";
import { Area, ContentFrame } from "./ContentPage";

interface Draft {
  id?: number;
  name: string;
  description: string;
  kind: "simulated" | "historical";
  is_published: boolean;
  weeks: Week[] | null;
}

const WEEK: Week = { shares: 0, bonds: 0, gold: 0, headline: "" };
const EMPTY: Draft = { name: "", description: "", kind: "simulated", is_published: true, weeks: Array.from({ length: 8 }, () => WEEK) };
const [SHORTEST, LONGEST] = [4, 12];

function Weeks({ weeks, onChange }: { weeks: Week[]; onChange: (weeks: Week[]) => void }) {
  const change = (index: number, part: Partial<Week>) =>
    onChange(weeks.map((week, position) => (position === index ? { ...week, ...part } : week)));
  return (
    <>
      <div className="scroll">
        <table className="dense">
          <thead>
            <tr>
              <th scope="col">Week</th>
              {ASSET_LIST.map((name) => <th key={name} scope="col">{ASSETS[name]}: change (%)</th>)}
              <th scope="col">News shown with the prices</th>
            </tr>
          </thead>
          <tbody>
            {weeks.map((week, index) => (
              <tr key={index}>
                <th scope="row">{index + 1}</th>
                {ASSET_LIST.map((name) => (
                  <td key={name}>
                    <input
                      className="size" type="number" min={-50} max={50} step={0.1} required aria-label={`${ASSETS[name]}, week ${index + 1}`}
                      defaultValue={Number((week[name] * 100).toFixed(4))}
                      onChange={(event) => change(index, { [name]: (event.target.valueAsNumber || 0) / 100 })}
                    />
                  </td>
                ))}
                <td>
                  <input
                    className="headline" maxLength={300} value={week.headline} aria-label={`News, week ${index + 1}`}
                    onChange={(event) => change(index, { headline: event.target.value })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="actions">
        <button type="button" className="secondary" disabled={weeks.length >= LONGEST} onClick={() => onChange([...weeks, WEEK])}>Add a week</button>
        <button type="button" className="secondary" disabled={weeks.length <= SHORTEST} onClick={() => onChange(weeks.slice(0, -1))}>Remove the last week</button>
      </div>
    </>
  );
}

function ScenarioForm({ start, onDone }: { start: Draft; onDone: () => void }) {
  const [draft, setDraft] = useState(start);
  const save = useLearningChange(start.id === undefined ? "POST" : "PUT");
  return (
    <form
      className="wide-form"
      onSubmit={(event) => {
        event.preventDefault();
        const { name, description, is_published, weeks } = draft;
        save.mutate(
          { path: `/admin/scenarios${start.id === undefined ? "" : `/${start.id}`}`, body: { name, description, is_published, weeks } },
          { onSuccess: onDone },
        );
      }}
    >
      <Field label="Name" required maxLength={150} value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
      <Area label="Situation at the start" value={draft.description} onChange={(description) => setDraft({ ...draft, description })} />
      <label><input type="checkbox" checked={draft.is_published} onChange={(event) => setDraft({ ...draft, is_published: event.target.checked })} /> Visible to users</label>
      {draft.weeks ? <Weeks weeks={draft.weeks} onChange={(weeks) => setDraft({ ...draft, weeks })} /> : (
        <p className="muted">This scenario takes its prices from the real periods stored by the platform.</p>
      )}
      <FormMessage error={save.error} />
      <div className="actions">
        <button type="submit" disabled={save.isPending}>Save the scenario</button>
        <button type="button" className="secondary" onClick={onDone}>Cancel</button>
      </div>
    </form>
  );
}

export function MarketScenariosPage() {
  const [edited, setEdited] = useState<Draft | null>(null);
  const { data, error, isPending } = useQuery({
    queryKey: [...LEARNING, "admin-scenarios"], queryFn: () => api<(Draft & { id: number })[]>("/admin/scenarios"),
  });
  return (
    <ContentFrame title="Market scenarios">
      {edited ? (
        <>
          <h2>{edited.id === undefined ? "New scenario" : `Change “${edited.name}”`}</h2>
          <ScenarioForm key={edited.id ?? "new"} start={edited} onDone={() => setEdited(null)} />
        </>
      ) : (
        <>
          <p className="muted">A change does not touch the games already started.</p>
          <button type="button" onClick={() => setEdited(EMPTY)}>New scenario</button>
          {isPending && <Loading />}
          <FormMessage error={error} />
          {data && (
            <div className="scroll spaced">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Scenario</th>
                    <th scope="col">Prices</th>
                    <th scope="col">Visible</th>
                    <th scope="col">Change</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((scenario) => (
                    <tr key={scenario.id}>
                      <th scope="row">{scenario.name}</th>
                      <td>{scenario.kind === "simulated" ? `Invented, ${scenario.weeks?.length} weeks` : "Real period"}</td>
                      <td>{scenario.is_published ? "Yes" : "No"}</td>
                      <td>
                        <button type="button" className="secondary" aria-label={`Change ${scenario.name}`} onClick={() => setEdited(scenario)}>Change</button>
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
