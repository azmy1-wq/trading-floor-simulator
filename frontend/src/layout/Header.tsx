import { useMutation } from "@tanstack/react-query";
import { Bell, CircleHelp, Download, LogOut, Menu as MenuIcon, Moon, ShieldCheck, Sparkles, Sun, UserRound } from "lucide-react";
import { Link, useNavigate } from "react-router";
import { EventLine } from "../features/activity/Activity";
import { useActivity, useMarkSeen } from "../features/activity/api";
import { useAssistant } from "../features/assistant/context";
import { useAuth } from "../features/auth/AuthContext";
import { useMarket } from "../features/market/api";
import { formatDate, hasSimulated } from "../features/market/format";
import { DepositButton } from "../features/trading/DepositButton";
import { FormMessage } from "../lib/forms";
import { useInstall } from "../lib/install";
import { setTheme, useTheme } from "../lib/theme";
import { Empty, Failure, Loading } from "../lib/ui";
import { adminSections, allowed } from "../navigation";
import { Menu } from "./Menu";
import { Search } from "./Search";

const STATES = {
  running: { label: "Replay running", tone: "dot dot-good" },
  paused: { label: "Replay paused", tone: "dot dot-warn" },
  finished: { label: "Replay finished", tone: "dot" },
};

function MarketStatus() {
  const { data } = useMarket();
  if (!data) return null;
  const { clock } = data;
  if (!clock) return <span className="market-status"><span className="dot dot-warn" /> Importing prices</span>;
  const { label, tone } = STATES[clock.status];
  return (
    <span className="market-status" title="Past market days, replayed as if they were live. These are not real-time prices.">
      <span className={tone} />
      {hasSimulated(data.quotes) && <span className="badge badge-warn" title="The real prices could not be downloaded. The next successful import replaces the invented ones.">Simulated prices</span>}
      <span className={clock.status === "running" ? undefined : "always"}><strong>{label}</strong> <span className="number">{formatDate(clock.market_time)}, {clock.market_time.slice(11, 16)}</span></span>
    </span>
  );
}

function Notifications() {
  const activity = useActivity(8);
  const seen = useMarkSeen();
  const unread = activity.data?.unread ?? 0;
  return (
    <Menu
      label={unread > 0 ? `Notifications, ${unread} new` : "Notifications"} className="icon"
      button={<><Bell size={18} />{unread > 0 && <span className="count">{unread > 9 ? "9+" : unread}</span>}</>}
      onOpen={() => unread > 0 && seen.mutate()}
    >
      <h2>Notifications</h2>
      {activity.isPending && <Loading />}
      <Failure error={activity.error} onRetry={() => void activity.refetch()} />
      {activity.data?.events.length === 0 && (
        <Empty title="Nothing yet">Executed orders, refused orders and coupons of your portfolios appear here.</Empty>
      )}
      <ul className="events">{activity.data?.events.map((event) => <EventLine key={event.id} event={event} />)}</ul>
      <Link to="/portfolio/history">All orders and transactions</Link>
    </Menu>
  );
}

export function ThemeButton() {
  const next = useTheme() === "dark" ? "light" : "dark";
  return (
    <button type="button" className="ghost icon" aria-label={`Use the ${next} theme`} title={`Use the ${next} theme`} onClick={() => setTheme(next)}>
      {next === "light" ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}

const initials = (name: string) =>
  name.split(/[\s._-]+/).filter(Boolean).slice(0, 2).map((part) => part[0]?.toUpperCase()).join("");

function ProfileMenu() {
  const { user, can, signOut } = useAuth();
  const navigate = useNavigate();
  const install = useInstall();
  const leave = useMutation({ mutationFn: signOut, onSuccess: () => navigate("/sign-in") });
  if (!user) return null;
  const [admin] = allowed(adminSections, can);
  return (
    <Menu label="Your account" className="avatar-button" button={<span className="avatar">{initials(user.full_name ?? user.username)}</span>}>
      <p className="menu-user"><strong>{user.full_name ?? user.username}</strong><span className="muted">{user.email}</span></p>
      <Link className="menu-item" to="/profile"><UserRound size={16} /> Profile and preferences</Link>
      {admin && <Link className="menu-item" to={admin.pages[0]?.path ?? "/"}><ShieldCheck size={16} /> Administration</Link>}
      {install && <button type="button" className="menu-item ghost" onClick={install}><Download size={16} /> Install the app</button>}
      <button type="button" className="menu-item ghost" disabled={leave.isPending} onClick={() => leave.mutate()}>
        <LogOut size={16} /> Sign out
      </button>
      <FormMessage error={leave.error} />
    </Menu>
  );
}

function AssistantButton() {
  const { isOpen, setIsOpen } = useAssistant();
  return (
    <button type="button" className="ghost icon" aria-label="Trading assistant" title="Trading assistant" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
      <Sparkles size={18} />
    </button>
  );
}

export function Header({ onMenu }: { onMenu: () => void }) {
  const { can } = useAuth();
  return (
    <header className="header">
      <button type="button" className="ghost icon menu-button" aria-label="Open the menu" onClick={onMenu}><MenuIcon size={20} /></button>
      <Search />
      {can("market.read") && <MarketStatus />}
      <div className="header-tools">
        {can("trading.use") && <DepositButton />}
        {can("learning.use") && <AssistantButton />}
        {can("trading.use") && <Notifications />}
        <Link className="button ghost icon" to="/help" aria-label="Help" title="Help"><CircleHelp size={18} /></Link>
        <ThemeButton />
        <ProfileMenu />
      </div>
    </header>
  );
}
