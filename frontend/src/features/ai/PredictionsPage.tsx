import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { Loading } from "../../lib/ui";
import { useMarket } from "../market/api";
import { ClockBanner, formatDate } from "../market/format";
import { percent, ratio } from "../portfolio/format";
import { Anomalies } from "./Anomalies";
import { direction, usePredictions, useTones, variableName, type Predictions } from "./api";
import { ModelNotice, Record } from "./Notes";

export function PredictionTable({ predictions }: Pick<Predictions, "predictions">) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Asset</th>
            <th scope="col" className="number">Probability of a rise</th>
            <th scope="col">Direction</th>
            <th scope="col">Main variable</th>
          </tr>
        </thead>
        <tbody>
          {predictions.map((item) => (
            <tr key={item.symbol}>
              <th scope="row"><Link to={`/market/${item.symbol}`}>{item.name}</Link></th>
              <td className="number">{percent(item.probability)}</td>
              <td>{direction(item.probability)}</td>
              <td className="muted">{variableName(item.main_variable)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Tones() {
  const { data, error, isPending } = useTones();
  if (isPending) return <Loading />;
  if (!data) return <FormMessage error={error} />;
  if (data.length === 0) return <p>No article was read yet.</p>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Asset</th>
            <th scope="col" className="number">Positive</th>
            <th scope="col" className="number">Neutral</th>
            <th scope="col" className="number">Negative</th>
            <th scope="col" className="number">Average, from −1 to 1</th>
          </tr>
        </thead>
        <tbody>
          {data.map((item) => (
            <tr key={item.symbol}>
              <th scope="row"><Link to={`/market/${item.symbol}`}>{item.name}</Link></th>
              <td className="number">{item.positive}</td>
              <td className="number">{item.neutral}</td>
              <td className="number">{item.negative}</td>
              <td className="number">{ratio(item.score)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PredictionsPage() {
  const market = useMarket();
  const clock = market.data?.clock;
  const marketDate = clock?.market_time.slice(0, 10);
  const { data, error } = usePredictions(marketDate);
  const latest = data?.predictions.map(({ as_of }) => as_of).toSorted().at(-1);
  return (
    <section>
      <h1>Predictions</h1>
      {clock && <ClockBanner clock={clock} />}
      <FormMessage error={market.error ?? error} />
      {market.data && !clock && <p role="status">The first data import is in progress. Predictions follow it.</p>}
      {data && !data.model && <p role="status">The models are being trained. This takes about a minute.</p>}
      {data?.model && (
        <>
          <p>
            Probability that each asset is higher {data.model.horizon_days} trading days later
            {latest && `, calculated at the close of ${formatDate(latest)}`}. Open an asset to see why.
            Between 45% and 55%, the model does not choose a side. <Link to="/models">How the model is judged</Link>
          </p>
          <ModelNotice model={data.model} />
          <PredictionTable predictions={data.predictions} />
          <Record record={data.record} model={data.model} />
        </>
      )}
      {clock && (
        <>
          <h2>Unusual days in the last month</h2>
          <p className="muted">Each day is compared with the 60 days before it, for the same asset.</p>
          <Anomalies marketDate={marketDate} days={31} />
        </>
      )}
      <h2>Tone of the news</h2>
      <p className="muted">
        The last 20 articles of each asset, at their real dates. The tone is not used by the predictions: old
        articles are missing, so the model could not learn from them.
      </p>
      <Tones />
    </section>
  );
}
