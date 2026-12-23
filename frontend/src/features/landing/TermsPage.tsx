import { useEffect } from "react";
import { useLocation } from "react-router";
import { BRAND } from "../../brand";

export function TermsPage() {
  const { hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView?.();
    else window.scrollTo?.(0, 0);
  }, [hash]);
  return (
    <article className="wrap text-page">
      <h1>Terms of use</h1>
      <p className="muted">{BRAND.full} is a student project for learning. By creating an account, you accept these points.</p>
      <h2>Virtual money only</h2>
      <p>
        Portfolios, orders and gains are simulated. Nothing is bought or sold on a real market, and virtual money has no
        value outside the platform.
      </p>
      <h2>Demo card and rewards</h2>
      <p>
        The card is a drawing with a number that no payment network accepts. Its balance and the $100 reward are demo,
        promotional amounts inside the platform: they cannot be withdrawn, exchanged or spent in a real shop.
      </p>
      <h2>No investment advice</h2>
      <p>
        Predictions, recommendations and the trading agent show how methods work. They can be wrong, and past results
        say nothing certain about the future. Do not use them for real investments.
      </p>
      <h2 id="prices">Where prices come from</h2>
      <p>
        Prices are past daily prices, mostly from Yahoo Finance and FRED, replayed as if they were live. Movements inside a day
        are simulated between the real opening, highest, lowest and closing prices. Reference bonds are calculated from
        US government yields. When a download fails, invented prices replace the missing ones and are marked “Simulated”.
        They are never real-time quotes.
      </p>
      <h2 id="data">Your data</h2>
      <p>
        The platform stores your username, your email and full name (encrypted), a hash of your password that cannot be
        turned back into it, your answers of the first visit, and what you do with your virtual portfolios. Important
        actions are written to an audit log with their address on the network.
      </p>
      <p>
        The assistant keeps your conversation until you delete it. When the administrator has set an AI key, your
        questions, the last messages, and the asset or lesson on your screen are sent to the Claude API of Anthropic to
        write the answer. Your name, your email and your portfolios are not sent. Do not type personal data in a question.
      </p>
      <p>
        One cookie keeps you signed in. There is no advertising and no tracking. Other users see your username in the
        rankings of challenges, and administrators see your username, your results and the actions of the audit log.
      </p>
      <h2>Fair use</h2>
      <p>Keep your password to yourself, and do not try to reach the data of other users. An administrator can lock an account.</p>
    </article>
  );
}
