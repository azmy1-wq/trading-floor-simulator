import { Link, Navigate, type RouteObject } from "react-router";
import { ParametersPage } from "./features/parameters/ParametersPage";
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
      { index: true, element: <Navigate to="/system" replace /> },
      { path: "system", element: <SystemPage /> },
      { path: "parameters", element: <ParametersPage /> },
      { path: "*", element: <NotFound /> },
    ],
  },
];
