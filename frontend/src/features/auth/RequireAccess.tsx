import { Navigate, Outlet, useLocation } from "react-router";
import { useAuth } from "./AuthContext";

/** Hides screens the user cannot use. The API makes the real decision. */
export function RequireAccess({ permission }: { permission?: string }) {
  const { user, can } = useAuth();
  const location = useLocation();
  if (user === undefined) return <p role="status">Restoring your session…</p>;
  if (user === null) return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />;
  if (permission && !can(permission)) {
    return (
      <section>
        <h1>Access refused</h1>
        <p>Your role does not include this feature.</p>
      </section>
    );
  }
  return <Outlet />;
}
