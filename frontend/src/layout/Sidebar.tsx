import { ArrowLeft, ChevronsLeft, ChevronsRight, X } from "lucide-react";
import { Link, useLocation } from "react-router";
import { useAuth } from "../features/auth/AuthContext";
import { adminSections, allowed, isInside, sections } from "../navigation";
import { Logo } from "./Logo";

export function Sidebar({ collapsed, onCollapse, open, onClose }: {
  collapsed: boolean;
  onCollapse: () => void;
  /** Small screens: the sidebar is a drawer. */
  open: boolean;
  onClose: () => void;
}) {
  const { can } = useAuth();
  const { pathname } = useLocation();
  const isAdmin = pathname.startsWith("/admin");
  return (
    <>
      {open && <div className="backdrop" onClick={onClose} />}
      <aside className={open ? "sidebar sidebar-open" : "sidebar"} aria-label="Sections">
        <div className="sidebar-top">
          <Link to="/" aria-label="Trading Floor Simulator, start page"><Logo /></Link>
          <button type="button" className="ghost icon drawer-close" aria-label="Close the menu" onClick={onClose}><X size={20} /></button>
        </div>
        {isAdmin && <p className="sidebar-title">Administration</p>}
        <nav aria-label="Main">
          {allowed(isAdmin ? adminSections : sections, can).map((section) => {
            const { label, icon: Icon, pages: [first] } = section;
            const active = isInside(section, pathname);
            return first && (
              <Link key={label} to={first.path} data-guide={`page:${first.path}`} title={collapsed ? label : undefined} aria-current={active ? "page" : undefined} onClick={onClose}>
                <Icon size={18} aria-hidden="true" /> <span>{label}</span>
              </Link>
            );
          })}
        </nav>
        <div className="sidebar-bottom">
          {isAdmin && (
            <Link to="/" title={collapsed ? "Back to the platform" : undefined} onClick={onClose}>
              <ArrowLeft size={18} aria-hidden="true" /> <span>Back to the platform</span>
            </Link>
          )}
          <button type="button" className="ghost collapse" onClick={onCollapse} aria-label={collapsed ? "Expand the menu" : "Collapse the menu"}>
            {collapsed ? <ChevronsRight size={18} /> : <ChevronsLeft size={18} />} <span>Collapse</span>
          </button>
        </div>
      </aside>
    </>
  );
}
