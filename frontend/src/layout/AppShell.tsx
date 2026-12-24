import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { AssistantProvider } from "../features/assistant/AssistantProvider";
import { useAuth } from "../features/auth/AuthContext";
import { Guide } from "../features/guide/Guide";
import { useMarket, useMarketFeed } from "../features/market/api";
import { adminSections, allowed, isInside, sections } from "../navigation";
import { BottomBar } from "./BottomBar";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";

const COLLAPSED = "sidebar-collapsed";

/** The pages of the current section, above the content. */
function Tabs() {
  const { can } = useAuth();
  const { pathname } = useLocation();
  const nav = useRef<HTMLElement>(null);
  // On a phone, the tabs scroll sideways: the current one must be visible.
  useEffect(() => {
    nav.current?.querySelector(".active")?.scrollIntoView?.({ block: "nearest", inline: "center" });
  }, [pathname]);
  const section = allowed([...sections, ...adminSections], can).find((item) => isInside(item, pathname));
  if (!section || section.pages.length < 2) return null;
  return (
    <nav ref={nav} className="tabs" aria-label={section.label}>
      {section.pages.map(({ path, label, end }) => <NavLink key={path} to={path} end={end} data-guide={`page:${path}`}>{label}</NavLink>)}
    </nav>
  );
}

/** One connection for all the pages that show live quotes. */
function MarketFeed() {
  useMarketFeed();
  return null;
}

/** Prices stay still once every stored day was played: everyone must know why. */
function ReplayEnd() {
  const { can } = useAuth();
  const { data } = useMarket();
  const { pathname } = useLocation();
  if (data?.clock?.status !== "finished" || pathname === "/admin/data") return null;
  return (
    <p className="notice" role="status">
      The market replay is finished: prices no longer move, and orders use the last ones.{" "}
      {can("data.manage")
        ? <Link to="/admin/data">Restart it on the Market data page</Link>
        : "An administrator can restart it."}
    </p>
  );
}

export function AppShell() {
  const { can } = useAuth();
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(COLLAPSED) === "yes");
  const [open, setOpen] = useState(false);
  useEffect(() => {
    window.scrollTo?.(0, 0);
  }, [pathname]);
  return (
    <AssistantProvider>
      <div className={collapsed ? "shell shell-collapsed" : "shell"}>
        {can("market.read") && <MarketFeed />}
        <a className="skip" href="#content">Skip to the content</a>
        <Sidebar
          collapsed={collapsed} open={open} onClose={() => setOpen(false)}
          onCollapse={() => {
            localStorage.setItem(COLLAPSED, collapsed ? "no" : "yes");
            setCollapsed(!collapsed);
          }}
        />
        <div className="shell-main">
          <Header onMenu={() => setOpen(true)} />
          <Tabs />
          <main id="content"><ReplayEnd /><Outlet /></main>
          <footer className="shell-footer">
            Virtual money and replayed past prices. Nothing here is a real trade, a real-time quote or investment advice.
          </footer>
          <BottomBar onMenu={() => setOpen(true)} />
        </div>
      </div>
      <Guide />
    </AssistantProvider>
  );
}
