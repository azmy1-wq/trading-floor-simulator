import { Link, Navigate, Outlet, useLocation } from "react-router";
import { Empty, Loading } from "../../lib/ui";
import { useAuth } from "./AuthContext";

/** Hides screens the user cannot use. The API makes the real decision. */
export function RequireAccess({ permission }: { permission?: string }) {
  const { user, hasLeft, can } = useAuth();
  const location = useLocation();
  if (user === undefined) return <Loading label="Restoring your session…" />;
  if (user === null) return <Navigate to="/sign-in" replace state={hasLeft ? null : { from: location.pathname }} />;
  if (!user.is_onboarded) return <Navigate to="/onboarding" replace />;
  if (permission && !can(permission)) {
    return (
      <section>
        <h1>Access refused</h1>
        <Empty title="Your role does not include this page" action={<Link className="button secondary" to="/">Back to the start page</Link>}>
          An administrator can change the permissions of your role.
        </Empty>
      </section>
    );
  }
  return <Outlet />;
}
