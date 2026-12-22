/** Each phase adds its screens here and in routes.tsx. */
export const navigation: { path: string; label: string; permission?: string }[] = [
  { path: "/parameters", label: "Parameters", permission: "parameters.read" },
  { path: "/admin/users", label: "Users", permission: "users.manage" },
  { path: "/admin/roles", label: "Roles", permission: "roles.manage" },
  { path: "/admin/audit", label: "Audit", permission: "audit.read" },
  { path: "/system", label: "System status" },
];
