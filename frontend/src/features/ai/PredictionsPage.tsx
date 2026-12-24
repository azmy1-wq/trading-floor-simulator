import { Link } from "react-router";
import { FormMessage } from "../../lib/forms";
import { About, Empty, Page, Panel } from "../../lib/ui";
import { useMarket } from "../market/api";
import { ClockBanner, formatDate } from "../market/format";
import { percent } from "../portfolio/format";
import { Anomalies } from "./Anomalies";
import { direction, usePredictions, variableName, type Predictions } from "./api";
import { ModelNotice, Record } from "./Notes";

/** The bar starts at one half, where the model does not know. */
function Probability({ value }: { value: number }) {
  const size = Math.min(Math.abs(value - 0.5) * 2.5, 0.5) * 100;
  return (
    <span className="probability">
      <span className="balance" aria-hidden="true">
        <span className={value < 0.5 ? "falling" : "rising"} style={{ width: `${size}%`, left: `${value < 0.5 ? 50 - size : 50}%` }} />
      </span>
      {percent(value)}
    </span>
  );
}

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
              <td className="number"><Probability value={item.probability} /></td>
              <td>{direction(item.probability)}</td>
              <td className="muted">{variableName(item.main_variable)}</td>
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
    <Page title="Market predictions" description={clock && <ClockBanner clock={clock} />}>
      <About
        items={[
          { title: "Input", text: "15 variables known at the close: past changes, volatility, indicators, S&P 500, interest rate and fear index." },
          { title: "Output", text: `The probability that each asset is higher ${data?.model?.horizon_days ?? 5} trading days later. Between 45% and 55%, no side is chosen.` },
          { title: "Evaluation", text: <>Tested on days that follow its training, against a constant answer. <Link to="/models">See the scores</Link></> },
          { title: "Limits", text: "Prices are close to unpredictable over a few days. Bonds have no prediction. This is not advice." },
        ]}
      />
      <FormMessage error={market.error ?? error} />
      {market.data && !clock && <Empty title="The first data import is in progress">Predictions follow it.</Empty>}
      {data && !data.model && <Empty title="The models are being trained">This takes about a minute.</Empty>}
      {data?.model && (
        <Panel title={latest ? `At the close of ${formatDate(latest)}` : "Predictions"} guide="predictions" actions={<Link to="/explain">Explain a prediction</Link>}>
          <ModelNotice model={data.model} />
          <PredictionTable predictions={data.predictions} />
          <Record record={data.record} model={data.model} />
        </Panel>
      )}
      {clock && (
        <Panel title="Unusual days in the last month">
          <p className="muted">Each day is compared with the 60 days before it, for the same asset. Found by an Isolation Forest model.</p>
          <Anomalies marketDate={marketDate} days={31} />
        </Panel>
      )}
    </Page>
  );
}
