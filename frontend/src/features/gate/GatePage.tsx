import { Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";
import { Logo } from "../../layout/Logo";
import { useAuth } from "../auth/AuthContext";
import { usePublicMarket, type Market } from "../market/api";
import { Change, formatDate, formatPrice } from "../market/format";
import { Bell } from "./Bell";
import { isMuted, ringBell, setMuted, silenceBell } from "./sound";
import { markRung } from "./visit";
import "../../styles/gate.css";

/** From the first strike to the sign-in page. */
const OPENING_MS = 1700;

/** Prices of the replay, running around the bell. The list is written twice so that it never ends. */
function Ticker({ market, isReversed }: { market: Market; isReversed?: boolean }) {
  const quotes = market.quotes.filter(({ is_trading }) => is_trading);
  if (quotes.length === 0) return null;
  const line = isReversed ? quotes.toReversed() : quotes;
  return (
    <div className={isReversed ? "ticker ticker-back" : "ticker"} aria-hidden="true">
      <div>
        {[0, 1].flatMap((copy) => line.map((quote) => (
          <span key={`${copy} ${quote.symbol}`}>
            <b>{quote.symbol}</b> {formatPrice(quote.price, quote.asset_class)} <Change value={quote.change_percent} />
          </span>
        )))}
      </div>
    </div>
  );
}

function Figures({ market }: { market: Market }) {
  const moves = market.quotes.filter(({ is_trading, change_percent }) => is_trading && change_percent !== null);
  const rising = moves.filter(({ change_percent }) => (change_percent ?? 0) > 0).length;
  const falling = moves.filter(({ change_percent }) => (change_percent ?? 0) < 0).length;
  const [largest] = moves.toSorted((a, b) => Math.abs(b.change_percent ?? 0) - Math.abs(a.change_percent ?? 0));
  return (
    <dl className="gate-figures">
      <div><dt>Assets on the floor</dt><dd>{market.quotes.length}</dd></div>
      <div><dt>Rising</dt><dd className="up">{rising}</dd></div>
      <div><dt>Falling</dt><dd className="down">{falling}</dd></div>
      {largest && <div><dt>Largest move</dt><dd>{largest.symbol} <Change value={largest.change_percent} /></dd></div>}
    </dl>
  );
}

export function GatePage() {
  const { user } = useAuth();
  const { data: market } = usePublicMarket();
  const navigate = useNavigate();
  const [muted, setIsMuted] = useState(isMuted);
  const [isRinging, setIsRinging] = useState(false);
  const [isBlocked, setIsBlocked] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  if (user) return <Navigate to="/start" replace />;

  const ring = () => {
    setIsRinging(true);
    markRung();
    void ringBell().then((played) => setIsBlocked(played === "blocked"));
    timer.current = setTimeout(() => void navigate("/sign-in", { viewTransition: true }), OPENING_MS);
  };
  const clock = market?.clock;
  return (
    <main className={isRinging ? "gate gate-opening" : "gate"}>
      <header className="gate-top">
        <Logo />
        <button
          type="button" className="ghost pill" aria-pressed={muted}
          onClick={() => {
            setMuted(!muted);
            setIsMuted(!muted);
            if (!muted) silenceBell();
          }}
        >
          {muted ? <VolumeX size={18} /> : <Volume2 size={18} />} {muted ? "Sound off" : "Sound on"}
        </button>
      </header>
      {market && <Ticker market={market} />}
      <section className="gate-stage">
        <h1>{isRinging ? "The market is open" : "Ring the bell. Open the market."}</h1>
        <Bell isRinging={isRinging} onRing={ring} />
        <p className="gate-hint" role="status">
          {isRinging
            ? isBlocked ? "Your browser blocked the sound. Taking you to the sign-in page…" : "Taking you to the sign-in page…"
            : "Press the bell to start your session."}
        </p>
        {market && <Figures market={market} />}
      </section>
      {market && <Ticker market={market} isReversed />}
      <footer className="gate-foot">
        <nav aria-label="Without the bell">
          <Link to="/sign-in" onClick={markRung}>Sign in</Link>
          <Link to="/register" onClick={markRung}>Create an account</Link>
          <Link to="/" onClick={markRung}>Discover the platform</Link>
        </nav>
        <small>
          {clock
            ? `Replay of ${formatDate(clock.market_time)}, ${clock.market_time.slice(11, 16)} New York time: ${market.quotes.some(({ source }) => source === "simulated") ? "some prices are invented" : "past prices, not real-time quotes"}. Virtual money only.`
            : "Virtual money only."}
        </small>
      </footer>
    </main>
  );
}
