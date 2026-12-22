import { Link, Navigate, type RouteObject } from "react-router";
import { RolesPage } from "./features/admin-roles/RolesPage";
import { UsersPage } from "./features/admin-users/UsersPage";
import { AuditPage } from "./features/audit/AuditPage";
import { RegisterPage } from "./features/auth/RegisterPage";
import { RequireAccess } from "./features/auth/RequireAccess";
import { SignInPage } from "./features/auth/SignInPage";
import { ParametersPage } from "./features/parameters/ParametersPage";
import { ProfilePage } from "./features/profile/ProfilePage";
import { SystemPage } from "./features/system/SystemPage";
import { AppShell } from "./layout/AppShell";

function NotFound() {
  return (
    <section>
      <h1>Page not found</h1>
      <Link to="/">Back to the start page</Link>
    </section>
  );
}

export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      { path: "sign-in", element: <SignInPage /> },
      { path: "register", element: <RegisterPage /> },
      { path: "system", element: <SystemPage /> },
      {
        element: <RequireAccess />,
        children: [
          { index: true, element: <Navigate to="/profile" replace /> },
          { path: "profile", element: <ProfilePage /> },
        ],
      },
      {
        element: <RequireAccess permission="parameters.read" />,
        children: [{ path: "parameters", element: <ParametersPage /> }],
      },
      {
        element: <RequireAccess permission="users.manage" />,
        children: [{ path: "admin/users", element: <UsersPage /> }],
      },
      {
        element: <RequireAccess permission="roles.manage" />,
        children: [{ path: "admin/roles", element: <RolesPage /> }],
      },
      {
        element: <RequireAccess permission="audit.read" />,
        children: [{ path: "admin/audit", element: <AuditPage /> }],
      },
      { path: "*", element: <NotFound /> },
    ],
  },
];
