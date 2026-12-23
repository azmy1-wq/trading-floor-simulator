import { Link, useNavigate, useParams } from "react-router";
import { About, Empty, Failure, Loading, Page, Panel } from "../../lib/ui";
import { useMarket } from "../market/api";
import { AssetSelect } from "../market/AssetSelect";
import { useModels } from "./api";
import { Forecast } from "./Forecast";
import { Importance } from "./ModelsPage";

/** Why the model answers what it answers: for one asset, then in general. */
export function ExplainPage() {
  const wanted = useParams().symbol?.toUpperCase();
  const navigate = useNavigate();
  const market = useMarket();
  const models = useModels();
  // The prices of bonds are calculated from interest rates: the model does not predict them.
  const quotes = market.data?.quotes.filter((quote) => quote.asset_class !== "bond") ?? [];
  const quote = wanted ? quotes.find(({ symbol }) => symbol === wanted) : quotes[0];
  const trend = models.data?.models.find(({ code }) => code === "trend");
  return (
    <Page
      title="Explainable AI" description="Why does the model expect a rise or a fall?"
      actions={quote && <AssetSelect quotes={quotes} value={quote.symbol} onChange={(next) => void navigate(`/explain/${next}`)} />}
    >
      <About
        items={[
          { title: "Input", text: "The last prediction of the trend model for one asset, and the 15 variables it used." },
          { title: "Output", text: "The effect of each variable, in points of probability, from the average answer of the model to this one." },
          { title: "Method", text: "SHAP values. Their sum gives back the prediction exactly." },
          { title: "Limits", text: "They explain the model, not the causes of price moves. A weak model stays weak once explained." },
        ]}
      />
      {market.isPending && <Loading />}
      {!market.data && <Failure error={market.error} onRetry={() => void market.refetch()} />}
      {market.data && !quote && (
        <Empty title={wanted ? `${wanted} has no prediction` : "No prediction yet"}>
          {wanted ? "Choose a share, a commodity or a currency." : "Predictions follow the first data import."}{" "}
          {wanted && <Link to="/explain">Choose another asset</Link>}
        </Empty>
      )}
      {quote && (
        <section className="panel" aria-label={`Explanation for ${quote.name}`}>
          <Forecast key={quote.symbol} symbol={quote.symbol} marketDate={market.data?.clock?.market_time.slice(0, 10)} />
        </section>
      )}
      {trend && trend.importance.length > 0 && (
        <Panel title="For all the assets" actions={<Link to="/models">Quality of the model</Link>}>
          <Importance items={trend.importance} loss="ROC-AUC lost without it" />
        </Panel>
      )}
    </Page>
  );
}
