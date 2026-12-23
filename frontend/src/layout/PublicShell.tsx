import { Link, NavLink, Outlet, useLocation } from "react-router";
import { useAuth } from "../features/auth/AuthContext";
import { ThemeButton } from "./Header";
import { BRAND } from "../brand";
import { Logo } from "./Logo";

/** The pages that visitors can read without an account. */
export function PublicShell() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const isLanding = pathname === "/";
  return (
    <div className="public">
      <header className="public-header">
        <Link to="/" aria-label={`${BRAND.full}, start page`}><Logo /></Link>
        <nav aria-label="Main">
          <NavLink to="/explore">Markets</NavLink>
          {isLanding && (
            <>
              <a href="#trading">Trading</a>
              <a href="#ai">AI</a>
              <a href="#risk">Risk</a>
              <a href="#education">Learn</a>
            </>
          )}
        </nav>
        <div className="public-tools">
          <ThemeButton />
          {user ? <Link className="button" to="/dashboard">Open the platform</Link> : (
            <>
              <Link className="button ghost" to="/sign-in">Sign in</Link>
              <Link className="button" to="/register">Get started</Link>
            </>
          )}
        </div>
      </header>
      <main><Outlet /></main>
      <footer className="public-footer">
        <div>
          <Logo />
          <p>A virtual trading floor to learn markets, risk and artificial intelligence. No real money, no real orders.</p>
        </div>
        <nav aria-label="Platform">
          <h2>Platform</h2>
          <Link to="/explore">Explore markets</Link>
          <Link to="/register">Create an account</Link>
          <Link to="/sign-in">Sign in</Link>
        </nav>
        <nav aria-label="Information">
          <h2>Information</h2>
          <Link to="/terms">Terms of use</Link>
          <Link to="/terms#data">Your data</Link>
          <Link to="/terms#prices">Where prices come from</Link>
        </nav>
        <p className="public-note">ESPRIT, FinTech engineering project, academic year 2026–2027. Charts by TradingView Lightweight Charts™.</p>
      </footer>
    </div>
  );
}
