import { NavLink, Outlet } from "react-router";
import { navigation } from "../navigation";

export function AppShell() {
  return (
    <div className="shell">
      <header>
        <span className="brand">Trading Floor Simulator</span>
        <nav aria-label="Main">
          {navigation.map(({ path, label }) => (
            <NavLink key={path} to={path}>
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
