import { formatDate } from "../market/format";
import { percent } from "../portfolio/format";
import type { ModelSummary, TrackRecord } from "./api";

/** Warnings that must stand next to any prediction. */
export function ModelNotice({ model }: { model: ModelSummary }) {
  if (model.is_useful && !model.is_synthetic) return null;
  return (
    <p className="notice">
      {!model.is_useful &&
        "In its tests, this model was not better than always giving the same answer. Read its predictions as an example of the method, not as advice. "}
      {model.is_synthetic && "It learned from simulated prices."}
    </p>
  );
}

export function Record({ record, model }: { record: TrackRecord | null; model: ModelSummary }) {
  return (
    <p>
      {record
        ? `Of ${record.count.toLocaleString("en-US")} finished predictions, ${percent(record.right_share)} gave the right direction. Always answering “rise” would have been right ${percent(record.up_share)} of the time.${record.count < 1000 ? " This is too few to conclude." : ""}`
        : `No prediction is finished yet: each one needs ${model.horizon_days} trading days.`}{" "}
      <span className="muted">
        The model stopped learning before {formatDate(model.trained_until)}, so these days were new to it.
      </span>
    </p>
  );
}
