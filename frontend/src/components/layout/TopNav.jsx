// Top bar. Phones: logo + location. Desktop (md = 768px and up): also the main nav links.
import { Link, NavLink } from "react-router";
import { useDeliveryLocation } from "../../context/LocationContext.jsx";
import { NAV_ITEMS } from "./navItems.js";

export default function TopNav({ demoClock }) {
  const { location, openPicker } = useDeliveryLocation();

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
            <span className="hidden sm:inline">Delivering to: </span>
            <span className="font-semibold text-stone-800">{location?.label ?? "Choose spot"}</span>
          </span>
          <span aria-hidden="true">▾</span>
        </button>

        {demoClock && (
          <span
            className="hidden shrink-0 rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800 sm:inline"
            title="DEMO_CLOCK is set in backend/.env: the app is pretending it is a different time"
          >
            🕘 Demo time
          </span>
        )}

        <nav className="ml-auto hidden items-center gap-1 md:flex" aria-label="Main">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                `rounded-full px-3 py-1.5 text-sm font-medium transition-colors ${
                  isActive ? "bg-brand-50 text-brand-600" : "text-stone-600 hover:bg-stone-100"
                }`
              }
            >
              <span aria-hidden="true">{item.emoji}</span> {item.label}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  );
}
