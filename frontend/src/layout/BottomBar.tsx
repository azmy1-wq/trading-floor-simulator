import { Menu as MenuIcon } from "lucide-react";
import { Link, useLocation } from "react-router";
import { useAuth } from "../features/auth/AuthContext";
import { allowed, isInside, sections } from "../navigation";

/** The sections used most, within reach of the thumb. */
const MAIN = ["Overview", "Markets", "Trading", "Portfolio"];

/** Phones only. The last button opens the whole menu. */
export function BottomBar({ onMenu }: { onMenu: () => void }) {
  const { can } = useAuth();
  const { pathname } = useLocation();
  const main = allowed(sections, can).filter(({ label }) => MAIN.includes(label));
  const isElsewhere = !main.some((section) => isInside(section, pathname));
  return (
    <nav className="bottom-bar" aria-label="Shortcuts">
      {main.map((section) => {
        const { label, icon: Icon, pages: [first] } = section;
        return first && (
          <Link key={label} to={first.path} data-guide={`page:${first.path}`} aria-current={isInside(section, pathname) ? "page" : undefined}>
            <Icon size={20} aria-hidden="true" /> {label}
          </Link>
        );
      })}
      <button type="button" className="ghost" data-guide="menu" aria-current={isElsewhere || undefined} onClick={onMenu}><MenuIcon size={20} aria-hidden="true" /> Menu</button>
    </nav>
  );
}
