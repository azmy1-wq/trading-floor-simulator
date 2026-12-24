import {
  Activity, BookOpen, BrainCircuit, BriefcaseBusiness, CandlestickChart, ChartNoAxesCombined, CreditCard, Database, Eye,
  FileClock, GraduationCap, Landmark, LayoutDashboard, LineChart, ServerCog, Settings, ShieldCheck, Umbrella, Users,
  type LucideIcon,
} from "lucide-react";

export interface PageLink {
  path: string;
  label: string;
  permission?: string;
  /** Active on this address only, not on the ones below it. */
  end?: boolean;
}

/** One entry of the sidebar. Its pages appear as tabs above the content. */
export interface Section {
  label: string;
  icon: LucideIcon;
  pages: PageLink[];
  /** Other addresses that belong to the section, for example the page of one asset. */
  also?: string[];
}

export const sections: Section[] = [
  { label: "Overview", icon: LayoutDashboard, pages: [{ path: "/dashboard", label: "Overview", permission: "trading.use" }] },
  { label: "Markets", icon: LineChart, pages: [{ path: "/market", label: "Markets", permission: "market.read" }] },
  { label: "Trading", icon: CandlestickChart, pages: [{ path: "/trade", label: "Trading", permission: "trading.use" }] },
  {
    label: "Portfolio", icon: BriefcaseBusiness,
    pages: [
      { path: "/portfolio", label: "Positions and performance", permission: "trading.use", end: true },
      { path: "/portfolio/history", label: "Orders and transactions", permission: "trading.use" },
    ],
  },
  { label: "Watchlist", icon: Eye, pages: [{ path: "/watchlist", label: "Watchlist", permission: "market.read" }] },
  {
    label: "Financial Analysis", icon: ChartNoAxesCombined,
    pages: [
      { path: "/analysis", label: "Asset analysis", permission: "market.read" },
      { path: "/strategies", label: "Strategy tests", permission: "backtests.use" },
      { path: "/economy", label: "Economy", permission: "market.read" },
      { path: "/news", label: "News", permission: "market.read" },
    ],
  },
  {
    label: "AI Intelligence", icon: BrainCircuit,
    pages: [
      { path: "/predictions", label: "Predictions", permission: "market.read" },
      { path: "/sentiment", label: "Sentiment", permission: "market.read" },
      { path: "/recommendations", label: "Recommendations", permission: "trading.use" },
      { path: "/agent", label: "Trading agent", permission: "agent.use" },
      { path: "/explain", label: "Explainable AI", permission: "market.read" },
      { path: "/models", label: "Models", permission: "market.read" },
    ],
  },
  {
    label: "Banking & Risk", icon: Landmark,
    pages: [
      { path: "/risk", label: "Portfolio risk", permission: "trading.use" },
      { path: "/stress", label: "Bank stress tests", permission: "stress.use" },
      { path: "/banking/conventional", label: "Conventional banking", permission: "stress.use" },
      { path: "/banking/islamic", label: "Islamic banking", permission: "stress.use" },
    ],
  },
  {
    label: "Insurance & Actuarial", icon: Umbrella,
    pages: [
      { path: "/insurance", label: "Actuarial pricing", permission: "actuarial.use", end: true },
      { path: "/insurance/quotes", label: "Policies and premiums", permission: "actuarial.use" },
      { path: "/insurance/reserves", label: "Claims and reserves", permission: "actuarial.use" },
    ],
  },
  {
    label: "Learn", icon: GraduationCap,
    pages: [
      { path: "/learn", label: "Learn hub", permission: "learning.use", end: true },
      { path: "/learn/courses", label: "Courses", permission: "learning.use" },
      { path: "/learn/scenarios", label: "Market scenarios", permission: "learning.use" },
      { path: "/learn/challenges", label: "Challenges", permission: "learning.use" },
    ],
  },
  { label: "Card", icon: CreditCard, pages: [{ path: "/card", label: "Demo card", permission: "learning.use" }] },
];

/** The separate area of administrators. */
export const adminSections: Section[] = [
  {
    label: "Supervision", icon: Activity,
    pages: [
      { path: "/admin/overview", label: "Statistics", permission: "platform.supervise", end: true },
      { path: "/admin/overview/users", label: "Performance of users", permission: "platform.supervise" },
      { path: "/admin/overview/results", label: "Simulation results", permission: "platform.supervise" },
    ],
  },
  { label: "Users", icon: Users, pages: [{ path: "/admin/users", label: "Users", permission: "users.manage" }] },
  {
    label: "Roles and permissions", icon: ShieldCheck,
    pages: [{ path: "/admin/roles", label: "Roles and permissions", permission: "roles.manage" }],
  },
  { label: "Market data", icon: Database, pages: [{ path: "/admin/data", label: "Market data", permission: "data.manage" }] },
  {
    label: "Model monitoring", icon: BrainCircuit,
    pages: [{ path: "/admin/models", label: "Model monitoring", permission: "models.manage" }],
  },
  {
    label: "Learning content", icon: BookOpen,
    pages: [
      { path: "/admin/learning", label: "Courses", permission: "learning.manage", end: true },
      { path: "/admin/learning/scenarios", label: "Market scenarios", permission: "learning.manage" },
      { path: "/admin/learning/challenges", label: "Challenges", permission: "learning.manage" },
      { path: "/admin/learning/videos", label: "Video lessons", permission: "learning.manage" },
      { path: "/admin/learning/claims", label: "Reward claims", permission: "learning.manage" },
    ],
  },
  {
    label: "Settings", icon: Settings,
    pages: [{ path: "/admin/settings", label: "Settings", permission: "parameters.manage" }],
  },
  { label: "Audit log", icon: FileClock, pages: [{ path: "/admin/audit", label: "Audit log", permission: "audit.read" }] },
  {
    label: "System status", icon: ServerCog,
    pages: [{ path: "/admin/system", label: "System status", permission: "platform.supervise" }],
  },
];

type Can = (permission: string) => boolean;

/** Only what the user may open. A section without any page disappears. */
export function allowed(list: Section[], can: Can): Section[] {
  return list
    .map((section) => ({ ...section, pages: section.pages.filter(({ permission }) => !permission || can(permission)) }))
    .filter(({ pages }) => pages.length > 0);
}

export const isUnder = (path: string, address: string) => address === path || address.startsWith(`${path}/`);

export const isInside = (section: Section, address: string) =>
  section.pages.some(({ path }) => isUnder(path, address)) || (section.also ?? []).some((path) => isUnder(path, address));
