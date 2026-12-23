import type { ReactNode } from "react";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { formatDate, Source } from "../market/format";
import { percent } from "../portfolio/format";
import { useModelCommand, useModels, variableName, type Model, type Models, type Scores, type Version } from "./api";

const CANDIDATES: Record<string, string> = {
  always_same: "Always the same answer",
  logistic_regression: "Logistic regression",
  gradient_boosting: "Gradient boosting (used)",
};
const ALGORITHMS: Record<string, string> = {
  gradient_boosting: "Gradient boosting",
  isolation_forest: "Isolation Forest",
  word_list: "Word list",
  linear: "Linear regression",
};
const STATES = { queued: "waiting", running: "in progress", done: "finished", failed: "failed" };

function TrendQuality({ version }: { version: Version }) {
  const { scores, periods } = version.metrics as {
    scores: Record<string, Scores>;
    periods: { start: string; end: string }[];
  };
  return (
    <>
      <p>
        Tested {periods.length} times on days that follow the training days, from{" "}
        {formatDate(periods[0]?.start ?? "")} to {formatDate(periods.at(-1)?.end ?? "")}. A model is useful only if it
        does better than the first line.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Method</th>
              <th scope="col" className="number">Right direction</th>
              <th scope="col" className="number">Balanced accuracy</th>
              <th scope="col" className="number">ROC-AUC</th>
              <th scope="col" className="number">Brier score</th>
            </tr>
          </thead>
          <tbody>
            {Object.keys(CANDIDATES).filter((name) => scores[name]).map((name) => (
              <tr key={name}>
                <th scope="row">{CANDIDATES[name]}</th>
                <td className="number">{percent(scores[name]?.accuracy ?? 0)}</td>
                <td className="number">{percent(scores[name]?.balanced_accuracy ?? 0)}</td>
                <td className="number">{scores[name]?.roc_auc.toFixed(3)}</td>
                <td className="number">{scores[name]?.brier.toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Balanced accuracy counts rises and falls equally: 50% is chance. ROC-AUC: 0.5 is chance, 1 is perfect. Brier
        score: error of the probabilities, lower is better.
      </p>
    </>
  );
}

function AnomalyQuality({ version }: { version: Version }) {
  const counts = version.metrics as Record<"days" | "flagged" | "rule_flagged" | "both_flagged", number>;
  return (
    <p>
      The model flags {counts.flagged} of {counts.days.toLocaleString("en-US")} days. A simple rule, a move above 3 standard
      deviations, flags {counts.rule_flagged}. Both agree on {counts.both_flagged}. The model also looks at the volume and at
      the distance from low to high.
    </p>
  );
}

function ToneQuality({ version }: { version: Version }) {
  const counts = version.metrics as Record<"positive_words" | "negative_words", number>;
  return (
    <p>
      The list holds {counts.positive_words} positive and {counts.negative_words} negative words of financial English. A
      negation just before a word reverses it. The list misses irony and context, and its quality has not been measured on
      articles labelled by people.
    </p>
  );
}

const ESTIMATORS: Record<string, string> = {
  no_change: "Bad loans do not change",
  linear: "Linear regression (used)",
  gradient_boosting: "Gradient boosting",
};

function BadLoanQuality({ version }: { version: Version }) {
  const { scores, periods, countries } = version.metrics as {
    periods: { start: number; end: number; rows: number; error: number; no_change_error: number }[];
    scores: Record<string, { error: number; r2: number }>;
    countries: number;
  };
  return (
    <>
      <p>
        Learned from {countries} countries and tested on years that follow the training years. A model is useful only if its
        error is smaller than on the first line. The stress tests use it.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Method</th>
              <th scope="col" className="number">Usual error, in points of bad loans</th>
              <th scope="col" className="number">Share of the changes explained</th>
            </tr>
          </thead>
          <tbody>
            {Object.keys(ESTIMATORS).filter((name) => scores[name]).map((name) => (
              <tr key={name}>
                <th scope="row">{ESTIMATORS[name]}</th>
                <td className="number">{scores[name]?.error.toFixed(2)}</td>
                <td className="number">{percent(scores[name]?.r2 ?? 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details>
        <summary>Linear regression, period by period</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Tested years</th>
                <th scope="col" className="number">Countries and years</th>
                <th scope="col" className="number">Usual error</th>
                <th scope="col" className="number">Error if bad loans do not change</th>
              </tr>
            </thead>
            <tbody>
              {periods.map(({ start, end, rows, error, no_change_error }) => (
                <tr key={start}>
                  <th scope="row">{start === end ? start : `${start} to ${end}`}</th>
                  <td className="number">{rows}</td>
                  <td className="number">{error.toFixed(2)}</td>
                  <td className="number">{no_change_error.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <p className="muted">
        The linear model is used even if gradient boosting is slightly better: a stress test asks about years worse than any
        year of the data, and a model made of trees gives the same answer to all of them.
      </p>
    </>
  );
}

const QUALITY: Record<Model["code"], (props: { version: Version }) => ReactNode> = {
  trend: TrendQuality,
  anomaly: AnomalyQuality,
  news_tone: ToneQuality,
  bad_loans: BadLoanQuality,
};

/** The length of a bar compares the variables. The numbers carry the same information. */
function Importance({ items, loss: lossName }: { items: Model["importance"]; loss: string }) {
  const largest = Math.max(...items.map(({ size }) => size));
  return (
    <>
      <h3>Variables that count most</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Variable</th>
              <th scope="col">Average effect (SHAP)</th>
              <th scope="col" className="number">{lossName}</th>
            </tr>
          </thead>
          <tbody>
            {items.map(({ name, size, loss }) => (
              <tr key={name}>
                <th scope="row">{variableName(name)}</th>
                <td className="effect">
                  <span className="bar" aria-hidden="true">
                    <span style={{ width: `${largest > 0 ? (size / largest) * 100 : 0}%` }} />
                  </span>
                  <span>{size.toFixed(3)}</span>
                </td>
                <td className="number">{(Math.round(loss * 1000) / 1000 || 0).toFixed(3).replace("-", "−")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        The first figure is the average size of the effect, up or down, in log-odds. The second is a check on days the model
        did not learn from: near or below zero, the variable did not help there.
      </p>
    </>
  );
}

function Versions({ model, command, disabled }: {
  model: Model;
  command: ReturnType<typeof useModelCommand>;
  disabled: boolean;
}) {
  const { can } = useAuth();
  return (
    <details>
      <summary>Versions ({model.versions.length})</summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Version</th>
              <th scope="col">Created</th>
              <th scope="col">Method</th>
              <th scope="col">Learned from</th>
              <th scope="col">State</th>
            </tr>
          </thead>
          <tbody>
            {model.versions.map((version) => (
              <tr key={version.id}>
                <th scope="row">{version.version}</th>
                <td className="nowrap">{new Date(version.created_at).toLocaleString("en-GB")}</td>
                <td>{ALGORITHMS[version.algorithm] ?? version.algorithm}</td>
                <td>
                  {version.dataset ? (
                    <>
                      {version.dataset.row_count.toLocaleString("en-US")} lines, {formatDate(version.dataset.first_day)} to{" "}
                      {formatDate(version.dataset.last_day)}{" "}
                      {version.dataset.is_synthetic && <Source value="simulated" />}
                      <br />
                      <small className="muted">Data fingerprint {version.dataset.checksum.slice(0, 12)}</small>
                    </>
                  ) : "No training"}
                </td>
                <td>
                  {version.status === "active" && <span className="badge badge-good">In use</span>}
                  {version.status === "archived" && !can("models.manage") && "Archived"}
                  {version.status === "archived" && can("models.manage") && (
                    <button
                      type="button" className="secondary" disabled={disabled}
                      aria-label={`Use version ${version.version} of ${model.name}`}
                      onClick={() => command.mutate(`/versions/${version.id}/activate`)}
                    >
                      Use this version
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function LastTraining({ training }: { training: NonNullable<Models["last_training"]> }) {
  return (
    <p className={training.status === "failed" ? "message message-bad" : "muted"}>
      Last update: {STATES[training.status]}, requested on {new Date(training.created_at).toLocaleString("en-GB")}.{" "}
      {training.error}
    </p>
  );
}

export function ModelsPage() {
  const { can } = useAuth();
  const { data, error, isPending, isBusy } = useModels();
  const command = useModelCommand();
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  const disabled = isBusy || command.isPending;
  return (
    <section>
      <h1>AI models</h1>
      <p className="muted">
        The models of prices learn only from days before the start of the market replay. Each training is kept as a version, with the
        data it used and its results.
      </p>
      <FormMessage error={command.error ?? error} />
      {can("models.manage") && (
        <button type="button" disabled={disabled} onClick={() => command.mutate("/train")}>
          {isBusy ? "Training in progress…" : "Train again"}
        </button>
      )}
      {data.last_training && <LastTraining training={data.last_training} />}
      {data.models.map((model) => {
        const active = model.versions.find(({ status }) => status === "active");
        const Quality = QUALITY[model.code];
        return (
          <section key={model.code} aria-label={model.name}>
            <h2>{model.name}</h2>
            <p>{model.description}</p>
            {!active && <p role="status">Not ready yet. It is prepared after the first data import.</p>}
            {active && <Quality version={active} />}
            {model.importance.length > 0 && (
              <Importance
                items={model.importance}
                loss={model.code === "bad_loans" ? "Error added without it (points)" : "ROC-AUC lost without it"}
              />
            )}
            {model.versions.length > 0 && <Versions model={model} command={command} disabled={disabled} />}
          </section>
        );
      })}
    </section>
  );
}
