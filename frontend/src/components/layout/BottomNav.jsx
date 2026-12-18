// App-style bottom tab bar, phones only (md:hidden hides it from 768px up).
import { NavLink } from "react-router";
import { useCart } from "../../context/CartContext.jsx";
import { NAV_ITEMS } from "./navItems.js";

export default function BottomNav() {
  const { cart } = useCart();

  return (
    <nav
      className="pb-safe fixed inset-x-0 bottom-0 z-20 border-t border-stone-200 bg-white md:hidden"
      aria-label="Main"
    >
      <div className="grid grid-cols-4">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 py-2 text-xs font-medium ${
                isActive ? "text-brand-600" : "text-stone-500"
              }`
            }
          >
            <span className="relative text-xl leading-none" aria-hidden="true">
              {item.emoji}
              {item.to === "/cart" && cart?.item_count > 0 && <CountDot count={cart.item_count} />}
            </span>
            {item.label}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}

function CountDot({ count }) {
  return (
    <span className="absolute -top-1.5 -right-3 grid h-4 min-w-4 place-items-center rounded-full bg-brand-500 px-1 text-[10px] font-bold text-white">
      {count}
    </span>
  );
}
