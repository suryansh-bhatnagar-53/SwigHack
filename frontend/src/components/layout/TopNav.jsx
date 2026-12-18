// Top bar. Phones: logo + location + account. Desktop (md = 768px and up): also the main nav links.
import { Link, NavLink } from "react-router";
import { useAuth } from "../../context/AuthContext.jsx";
import { useCart } from "../../context/CartContext.jsx";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import Avatar from "../ui/Avatar.jsx";
import { NAV_ITEMS } from "./navItems.js";

export default function TopNav({ demoClock }) {
  const { location, openPicker } = useDeliveryLocation();
  const { user } = useAuth();
  const { cart } = useCart();

  return (
    <header className="sticky top-0 z-20 border-b border-stone-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-3 px-4">
        <Link to="/" className="flex shrink-0 items-center gap-1.5 text-lg font-extrabold tracking-tight">
          <span aria-hidden="true">🍱</span>
          <span>
            Squad<span className="text-brand-500">Sync</span>
          </span>
        </Link>

        {/* Opens the location picker (components/discovery/LocationPicker.jsx) */}
        <button
          onClick={openPicker}
          className="flex min-w-0 items-center gap-1 rounded-full bg-stone-100 px-3 py-1.5 text-sm text-stone-500 hover:bg-stone-200"
        >
          <span aria-hidden="true">📍</span>
          <span className="truncate">
            {/* The words only where there's room: 640-767px (no nav yet) and 1024px+ */}
            <span className="hidden sm:inline md:max-lg:hidden">Delivering to: </span>
            <span className="font-semibold text-stone-800">{location?.label ?? "Choose spot"}</span>
          </span>
          <span aria-hidden="true">▾</span>
        </button>

        {demoClock && (
          <span
            className="hidden shrink-0 rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800 sm:inline"
            title="DEMO_CLOCK is set in backend/.env: the app is pretending it is a different time"
          >
            🕘<span className="md:max-lg:hidden"> Demo time</span>
          </span>
        )}

        <div className="ml-auto flex shrink-0 items-center gap-1">
          <nav className="hidden items-center gap-1 md:flex" aria-label="Main">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `rounded-full px-2.5 py-1.5 text-sm font-medium transition-colors lg:px-3 ${
                    isActive ? "bg-brand-50 text-brand-600" : "text-stone-600 hover:bg-stone-100"
                  }`
                }
              >
                <span aria-hidden="true">{item.emoji}</span> {item.label}
                {item.to === "/cart" && cart?.item_count > 0 && (
                  <span className="ml-1 rounded-full bg-brand-500 px-1.5 py-0.5 text-[10px] font-bold text-white">
                    {cart.item_count}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>

          {/* Logged in: my initial (and name on wide screens) -> account page. Else: Log in. */}
          {user ? (
            <Link
              to="/login"
              className="flex items-center gap-2 rounded-full p-0.5 hover:bg-stone-100 lg:pr-3"
              title={`Logged in as ${user.name}`}
            >
              <Avatar name={user.name} className="h-8 w-8 text-sm" />
              <span className="hidden text-sm font-semibold lg:inline">{user.name}</span>
            </Link>
          ) : (
            <Link
              to="/login"
              className="rounded-full bg-brand-500 px-3 py-1.5 text-sm font-semibold text-white hover:bg-brand-600"
            >
              Log in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
