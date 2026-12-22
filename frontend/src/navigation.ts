/** Each phase adds its screens here and in routes.tsx. */
export const navigation: { path: string; label: string; permission?: string }[] = [
  { path: "/dashboard", label: "Dashboard", permission: "trading.use" },
  { path: "/portfolio", label: "Portfolio", permission: "trading.use" },
  { path: "/risk", label: "Risk", permission: "trading.use" },
  { path: "/strategies", label: "Strategies", permission: "backtests.use" },
  { path: "/predictions", label: "Predictions", permission: "market.read" },
  { path: "/stress", label: "Stress tests", permission: "stress.use" },
  { path: "/models", label: "AI models", permission: "market.read" },
  { path: "/market", label: "Market", permission: "market.read" },
  { path: "/economy", label: "Economy", permission: "market.read" },
  { path: "/news", label: "News", permission: "market.read" },
  { path: "/parameters", label: "Parameters", permission: "parameters.read" },
  { path: "/admin/users", label: "Users", permission: "users.manage" },
  { path: "/admin/roles", label: "Roles", permission: "roles.manage" },
  { path: "/admin/audit", label: "Audit", permission: "audit.read" },
  { path: "/admin/data", label: "Data", permission: "data.manage" },
  { path: "/system", label: "System status" },
];
