import { useMutation } from "@tanstack/react-query";
import { NavLink, Outlet } from "react-router";
import { useAuth } from "../features/auth/AuthContext";
import { FormMessage } from "../lib/forms";
import { navigation } from "../navigation";

export function AppShell() {
  const { user, can, signOut } = useAuth();
  const leave = useMutation({ mutationFn: signOut });
  return (
    <div className="shell">
      <header>
        <span className="brand">Trading Floor Simulator</span>
        <nav aria-label="Main">
          {navigation
            .filter(({ permission }) => !permission || can(permission))
            .map(({ path, label }) => <NavLink key={path} to={path}>{label}</NavLink>)}
        </nav>
        <div className="account">
          {user && (
            <>
              <NavLink to="/profile">{user.username}</NavLink>
              <button type="button" className="secondary" disabled={leave.isPending} onClick={() => leave.mutate()}>
                Sign out
              </button>
            </>
          )}
          {user === null && <NavLink to="/sign-in">Sign in</NavLink>}
        </div>
      </header>
      <main>
        <FormMessage error={leave.error} />
        <Outlet />
      </main>
    </div>
  );
}
