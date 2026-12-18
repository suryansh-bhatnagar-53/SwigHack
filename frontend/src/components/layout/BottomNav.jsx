// App-style bottom tab bar, phones only (md:hidden hides it from 768px up, where the sidebar takes over).
import { NavLink } from "react-router";
import { useNotifications } from "../../context/NotificationsContext.jsx";
import CartCount from "./CartCount.jsx";
import RedCount from "./RedCount.jsx";
import { NAV_ITEMS } from "./navItems.js";

export default function BottomNav() {
  const { squadUnread } = useNotifications();
  return (
    <nav className="pb-safe fixed inset-x-0 bottom-0 z-20 border-t border-stone-200 bg-white md:hidden" aria-label="Main">
      <div className="grid grid-cols-5">
        {NAV_ITEMS.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 py-2 text-xs ${isActive ? "font-semibold text-brand-600" : "text-stone-500"}`
            }
          >
            <span className="relative">
              <Icon className="h-6 w-6" />
              {to === "/cart" && <CartCount />}
              {to === "/squad" && <RedCount count={squadUnread} />}
            </span>
            {label}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
