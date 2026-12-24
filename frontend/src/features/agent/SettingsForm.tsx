import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { Field, FormMessage, text } from "../../lib/forms";
import { useAgentChange, type AgentTest, type Settings } from "./api";
import { TestResult } from "./TestResult";

const DEFAULTS: Settings = { margin: 0.02, position_share: 0.1, max_invested: 0.9, stop_loss: 0.08 };

const FIELDS: { name: keyof Settings; label: string; hint: string; min: number; max: number; step: number }[] = [
  {
    name: "margin", label: "Caution (points)", min: 0, max: 20, step: 0.5,
    hint: "How far above the usual share of rises a prediction must be to buy. The same distance below makes it sell.",
  },
  {
    name: "position_share", label: "Size of a purchase (%)", min: 1, max: 25, step: 1,
    hint: "Part of the portfolio put in each purchase.",
  },
  {
    name: "max_invested", label: "Largest part invested (%)", min: 10, max: 95, step: 1,
    hint: "The rest always stays in cash.",
  },
  {
    name: "stop_loss", label: "Automatic sale after a fall of (%)", min: 2, max: 50, step: 1,
    hint: "Counted from the purchase price. It works even when the agent is stopped.",
  },
];

/** Settings of the agent, that can be tried on past prices before they are used. */
export function SettingsForm({ current }: { current: Settings | null }) {
  const save = useAgentChange<Settings>(current ? "PUT" : "POST", current ? "/settings" : "");
  const test = useMutation({
    mutationFn: (body: Settings) => api<AgentTest>("/agent/test", { method: "POST", body }),
  });
  const read = (form: HTMLFormElement) => {
    const data = new FormData(form);
    return Object.fromEntries(FIELDS.map(({ name }) => [name, Number(text(data, name)) / 100])) as unknown as Settings;
  };
  const values = current ?? DEFAULTS;
  return (
    <>
      <form
        className="wide-form"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(read(event.currentTarget));
        }}
      >
        <div className="cards choices">
          {FIELDS.map(({ name, ...field }) => (
            <Field
              key={name} name={name} type="number" required {...field}
              defaultValue={Number((values[name] * 100).toFixed(2))}
            />
          ))}
        </div>
        <FormMessage error={save.error ?? test.error} success={save.isSuccess && "Saved. The agent uses these settings from its next decision."} />
        <div className="row">
          <button type="submit" data-guide={current ? undefined : "agent-create"} disabled={save.isPending}>{current ? "Save the settings" : "Create and start my agent"}</button>
          <button
            type="button" className="secondary" disabled={test.isPending}
            onClick={(event) => {
              const form = event.currentTarget.form;
              if (form?.reportValidity()) test.mutate(read(form));
            }}
          >
            {test.isPending ? "Testing…" : "Test these settings on past prices"}
          </button>
        </div>
      </form>
      {test.data && <TestResult test={test.data} />}
    </>
  );
}
