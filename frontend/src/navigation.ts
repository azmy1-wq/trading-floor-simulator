/** Each phase adds its screens here and in routes.tsx. */
export const navigation: { path: string; label: string; permission?: string }[] = [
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
