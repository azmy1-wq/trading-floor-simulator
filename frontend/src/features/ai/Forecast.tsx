import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { Change, formatDate } from "../market/format";
import { percent } from "../portfolio/format";
import { Anomalies } from "./Anomalies";
import { direction, useAssetPrediction, type AssetPrediction } from "./api";
import { Explanation } from "./Explanation";
import { ModelNotice, Record } from "./Notes";

function Past({ prediction }: { prediction: AssetPrediction }) {
  return (
    <details>
      <summary>Last {prediction.past.length} predictions and their results</summary>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Close of</th>
              <th scope="col" className="number">Probability of a rise</th>
              <th scope="col" className="number">Change {prediction.model.horizon_days} days later</th>
              <th scope="col">Direction</th>
            </tr>
          </thead>
          <tbody>
            {prediction.past.map(({ as_of, probability, actual_return }) => (
              <tr key={as_of}>
                <th scope="row">{formatDate(as_of)}</th>
                <td className="number">{percent(probability)}</td>
                <td className="number">{actual_return === null ? "Not over" : <Change value={actual_return * 100} />}</td>
                <td>{actual_return !== null && (probability > 0.5 === actual_return > 0 ? "Right" : "Wrong")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/** The part of an asset's page written by the models. */
export function Forecast({ symbol, marketDate }: { symbol: string; marketDate: string | undefined }) {
  const { data, error, isPending } = useAssetPrediction(symbol, marketDate);
  return (
    <>
      <h2>AI prediction</h2>
      {isPending && <Loading />}
      <FormMessage error={error} />
      {data === null && <p>Not available yet. The models are trained after the first data import.</p>}
      {data && (
        <>
          <p className="quote">
            <strong>{percent(data.probability)}</strong> probability of a rise in the {data.model.horizon_days} trading
            days after the close of {formatDate(data.as_of)}. {direction(data.probability)}.
          </p>
          <ModelNotice model={data.model} />
          <Explanation prediction={data} />
          <Record record={data.record} model={data.model} />
          <Past prediction={data} />
        </>
      )}
      <h2>Unusual days in the last year</h2>
      <p className="muted">Compared with the 60 days before each one. Found by an Isolation Forest model.</p>
      <Anomalies marketDate={marketDate} days={365} symbol={symbol} />
    </>
  );
}
