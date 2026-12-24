import { Link } from "react-router";
import { Page, Panel } from "../../lib/ui";
import { useAuth } from "../auth/AuthContext";
import { GuideHelp } from "../guide/GuidePanels";

const WORDS: [string, string][] = [
  ["Market order", "Carried out at once, at the current price plus the spread and the slippage."],
  ["Limit order", "Waits until the market reaches your price. You can cancel it while it waits."],
  ["Stop-loss and take-profit", "Prices at which a position is sold for you. Set them on the Portfolio page."],
  ["Unrealized and realized P/L", "Profit or loss on what you still hold, and on what you have already sold."],
  ["Value at risk", "On 95 days out of 100, the loss of one day should stay below this amount."],
  ["Order book", "The prices waiting to buy and to sell. Here it is simulated around the replayed price."],
  ["Demo card", "Receives promotional credit when you learn. It is not money and works in no real shop."],
  ["Replay", "Past market days shown one after the other. One market day lasts about two minutes."],
];

export function HelpPage() {
  const { can } = useAuth();
  return (
    <Page title="Help" description="How the platform works, and what its words mean.">
      <div className="grid">
        <GuideHelp />
        <Panel title="Your first trade" className="span-6">
          <ol className="steps">
            <li><div><strong><Link to="/market">Find an asset</Link></strong><span>Search, filter by category, and press the star to follow it.</span></div></li>
            <li><div><strong><Link to="/trade">Prepare an order</Link></strong><span>Choose buy or sell, a quantity, and the type of order.</span></div></li>
            <li><div><strong>Read the check, then confirm</strong><span>The window shows the costs, the cash left and any risk limit reached.</span></div></li>
            <li><div><strong><Link to="/portfolio">Follow your portfolio</Link></strong><span>The value moves with the replay. Set automatic sales if you wish.</span></div></li>
          </ol>
        </Panel>
        <Panel title="Words" className="span-6">
          <dl className="words">{WORDS.map(([word, meaning]) => <div key={word}><dt>{word}</dt><dd>{meaning}</dd></div>)}</dl>
        </Panel>
        <Panel title="Keyboard" className="span-6">
          <p className="message">Press <kbd>/</kbd> to search, the arrows to choose, Enter to open and Escape to close.</p>
        </Panel>
        <Panel title="Go further" className="span-6">
          <ul className="links">
            {can("learning.use") && <li><Link to="/learn">Learn with short lessons, and keep a streak</Link></li>}
            {can("parameters.read") && <li><Link to="/parameters">See the costs and limits of the simulation</Link></li>}
            <li><Link to="/terms">Read the terms of use, and where prices come from</Link></li>
          </ul>
        </Panel>
      </div>
    </Page>
  );
}
