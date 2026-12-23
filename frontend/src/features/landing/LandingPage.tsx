import { Link, Navigate } from "react-router";
import { useAuth } from "../auth/AuthContext";
import { Loading } from "../../lib/ui";
import { hasRung } from "../gate/visit";
import { usePublicMarket } from "../market/api";
import { Change, formatPrice } from "../market/format";
import { ReplayPreview } from "./ReplayPreview";

/** The current prices of the replay, each one leading to its chart. */
function Tape() {
  const { data } = usePublicMarket();
  if (!data || data.quotes.length === 0) return null;
  return (
    <nav className="tape" aria-label="Prices of the replay">
      {data.quotes.filter(({ is_trading }) => is_trading).slice(0, 12).map((quote) => (
        <Link key={quote.symbol} to={`/explore/${quote.symbol}`}>
          <small>{quote.symbol}</small>
          <span>{formatPrice(quote.price, quote.asset_class)} <Change value={quote.change_percent} /></span>
        </Link>
      ))}
    </nav>
  );
}

export function LandingPage() {
  const { user } = useAuth();
  // A signed-in user goes straight to work.
  if (user) return <Navigate to="/start" replace />;
  // A visit begins with the opening bell.
  if (!hasRung()) return user === null ? <Navigate to="/gate" replace /> : <Loading label="Restoring your session…" />;
  return (
    <>
      <div className="wrap hero">
        <div>
          <h1>Learn to trade before it costs you anything</h1>
          <p>
            A virtual trading floor on real past markets. Buy shares, bonds, commodities and currencies with virtual
            money, measure your risk, and see what artificial intelligence can and cannot predict.
          </p>
          <div className="actions">
            <Link className="button large" to="/register">Get started</Link>
            <Link className="button secondary large" to="/explore">Explore markets</Link>
          </div>
        </div>
        <ReplayPreview height={260} />
      </div>
      <Tape />
      <div className="wrap">
        <section className="story" id="trading">
          <div>
            <h2>Trade past days as if they were today</h2>
            <p>The platform replays real market days, step by step. You never see tomorrow, so every decision counts.</p>
          </div>
          <ol className="steps">
            <li><div><strong>Choose an asset</strong><span>Shares, reference bonds, commodities and currencies, with charts and indicators.</span></div></li>
            <li><div><strong>Prepare an order</strong><span>At market price or with a limit. Costs, spread and cash are shown before you confirm.</span></div></li>
            <li><div><strong>Pass the risk check</strong><span>The server refuses an order without enough cash, or above the limits of the portfolio.</span></div></li>
            <li><div><strong>Follow the result</strong><span>Positions, profit and loss, and a comparison with the S&amp;P 500 fund over the same days.</span></div></li>
          </ol>
        </section>
        <section className="story" id="ai">
          <div>
            <h2>Artificial intelligence that shows its work</h2>
            <p>Each model says what it used, how it scored on days it had never seen, and when it is no better than a simple guess.</p>
          </div>
          <dl>
            <div><dt>Predictions</dt><dd>The probability that an asset rises, with the variables that weighed most.</dd></div>
            <div><dt>Trading agent</dt><dd>It trades its own portfolio under your limits, and keeps a journal of its reasons.</dd></div>
            <div><dt>Recommendations</dt><dd>Changes to your portfolio, compared with what you hold now.</dd></div>
            <div><dt>News and unusual days</dt><dd>The tone of recent articles, and market days that do not look like the others.</dd></div>
          </dl>
        </section>
        <section className="story" id="risk">
          <div>
            <h2>Risk first, from a single trade to a bank</h2>
            <p>The same questions a risk desk asks, on your own portfolio and on whole institutions.</p>
          </div>
          <dl>
            <div><dt>Your portfolio</dt><dd>Value at risk, expected shortfall, volatility, beta, concentration and exposure limits.</dd></div>
            <div><dt>Bank stress tests</dt><dd>Conventional and Islamic banks under economic shocks, up to their capital ratios.</dd></div>
            <div><dt>Insurance</dt><dd>Premiums from real claims data, simulated results and reserves.</dd></div>
          </dl>
        </section>
        <section className="story" id="education">
          <div>
            <h2>Courses that end on the trading floor</h2>
            <p>Watch or read a short lesson, pass the quiz, then do the exercise with virtual money.</p>
          </div>
          <dl>
            <div><dt>Courses</dt><dd>Markets, asset classes, orders, diversification and risk, from beginner to advanced.</dd></div>
            <div><dt>Streak, levels and demo reward</dt><dd>Points for each lesson, five levels, and $100 of promotional credit on your demo card. It is not real money.</dd></div>
            <div><dt>Market scenarios</dt><dd>Live through a crash or a rebound, week after week, and compare your choices.</dd></div>
            <div><dt>Challenges</dt><dd>Everybody starts with the same capital. The best return leads the ranking.</dd></div>
          </dl>
        </section>
        <section className="closing">
          <div>
            <div>
              <h2>Open your virtual trading desk</h2>
              <p>You choose your starting capital. No bank details, no real orders.</p>
            </div>
            <Link className="button large" to="/register">Get started</Link>
          </div>
        </section>
      </div>
    </>
  );
}
