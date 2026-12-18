// Left navigation on tablets and desktops (md = 768px and up): logo, Home / Squad / Cart / Orders,
// who's logged in, and a « Collapse "shutter" that folds it down to icons. AppLayout remembers the
// choice in localStorage and moves the page over by the sidebar's width.
import { Link, NavLink } from "react-router";
import { useAuth } from "../../context/AuthContext.jsx";
import Avatar from "../ui/Avatar.jsx";
import { UserIcon } from "../ui/Icons.jsx";
import Logo from "../ui/Logo.jsx";
import { useNotifications } from "../../context/NotificationsContext.jsx";
import CartCount from "./CartCount.jsx";
import RedCount from "./RedCount.jsx";
import { NAV_ITEMS } from "./navItems.js";

export default function Sidebar({ collapsed, onToggle }) {
  const { user } = useAuth();
  const { squadUnread } = useNotifications();
  const centre = collapsed ? "justify-center" : "";

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-stone-200 bg-white transition-[width] duration-200 md:flex ${
        collapsed ? "w-[76px]" : "w-60"
      }`}
    >
      <NavLink to="/" className="flex h-20 items-center px-[18px]" aria-label="SquadSync home">
        <Logo compact={collapsed} />
      </NavLink>

      <nav className="flex-1 space-y-1 px-3" aria-label="Main">
        {NAV_ITEMS.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            title={collapsed ? label : undefined}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-3 font-semibold transition ${centre} ${
                isActive ? "bg-brand-50 text-brand-600" : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
              }`
            }
          >
            <span className="relative">
              <Icon />
              {to === "/cart" && <CartCount />}
              {to === "/squad" && <RedCount count={squadUnread} />}
            </span>
            {!collapsed && <span>{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Logged in: my initial + name -> the account page (log out is there). Else: Log in. */}
      <div className="mx-3 border-t border-stone-100 py-3">
        <Link
          to="/login"
          title={user ? `Logged in as ${user.name}` : "Log in"}
          className={`flex items-center gap-3 rounded-xl px-2 py-2 font-semibold text-stone-700 hover:bg-stone-100 ${centre}`}
        >
          {user ? <Avatar name={user.name} /> : <UserIcon />}
          {!collapsed && (
            <span className="min-w-0">
              <span className="block truncate">{user ? user.name : "Log in"}</span>
              {user && <span className="block text-xs font-normal text-stone-500">Account</span>}
            </span>
          )}
        </Link>
      </div>

      {/* The shutter: icons only / full width again */}
      <button
        onClick={onToggle}
        title={collapsed ? "Expand menu" : "Collapse menu"}
        aria-expanded={!collapsed}
        className={`mx-3 mb-3 flex items-center gap-3 rounded-xl border border-stone-200 px-3 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100 ${centre}`}
      >
        <span className="text-lg leading-none" aria-hidden="true">
          {collapsed ? "»" : "«"}
        </span>
        {!collapsed && "Collapse"}
      </button>
    </aside>
  );
}
