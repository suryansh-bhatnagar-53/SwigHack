// "🛵 Order on the way · 12 min" on every page while my squad's order is still being delivered
// (Phase 6). Phones: a bar just above the bottom nav (stacked above the "View cart" bar when that
// shows). Wider screens: a strip at the top of the page. The words come from the server
// (CartContext's poll of /api/carts/mine -> live_order). AppLayout decides where it shows.
import { Link } from "react-router";
import { useCart } from "../../context/CartContext.jsx";

export default function LiveOrderBar({ aboveCartBar }) {
  const { liveOrder } = useCart();
  if (!liveOrder) return null;
  const to = `/orders/${liveOrder.id}`;
  return (
    <>
      {/* Phones: two lines, like the "View cart" bar */}
      <Link
        to={to}
        className={`fixed inset-x-3 z-20 flex items-center justify-between gap-2 rounded-2xl bg-stone-900 px-4 py-2.5 text-white shadow-lg md:hidden ${
          aboveCartBar ? "bottom-[8.5rem]" : "bottom-[4.5rem]"
        }`}
      >
        <span className="min-w-0">
          <span className="block text-sm font-bold">🛵 Order on the way · {liveOrder.minutes_left} min</span>
          <span className="block truncate text-xs opacity-80">
            {liveOrder.restaurant_name} · {liveOrder.stage_label}
          </span>
        </span>
        <span className="shrink-0 text-sm font-bold">Track →</span>
      </Link>
      {/* Tablets and wider: one line under the top bar */}
      <Link
        to={to}
        className="mx-auto mt-3 hidden w-[calc(100%-4rem)] max-w-[1216px] items-center justify-between gap-3 rounded-xl bg-stone-900 px-4 py-2 text-sm text-white hover:bg-stone-800 md:flex"
      >
        <span className="min-w-0 truncate">
          🛵 <strong>Order on the way</strong> · {liveOrder.restaurant_name} · {liveOrder.stage_label}
        </span>
        <span className="shrink-0 font-bold">{liveOrder.minutes_left} min · Track →</span>
      </Link>
    </>
  );
}
