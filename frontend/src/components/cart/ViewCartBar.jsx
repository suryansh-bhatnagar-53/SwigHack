// Phones only: "2 items · ₹298 · View cart" bar just above the bottom nav, on the home page and
// menus (where the cart sidebar isn't visible). AppLayout decides where to show it.
import { Link } from "react-router";
import { useCart } from "../../context/CartContext.jsx";
import { formatRupees } from "../../lib/format.js";

export default function ViewCartBar() {
  const { cart } = useCart();
  if (!cart || cart.item_count === 0 || !cart.restaurant) return null; // a squad lobby has no restaurant yet
  const myShare = cart.members.length > 1 ? cart.bill?.shares.find((s) => s.is_me) : null;

  return (
    <Link
      to="/cart"
      className="fixed inset-x-3 bottom-[4.5rem] z-20 flex items-center justify-between rounded-2xl bg-brand-600 px-4 py-3 text-white shadow-lg md:hidden"
    >
      <span className="min-w-0">
        <span className="block text-sm font-bold">
          {cart.item_count} {cart.item_count === 1 ? "item" : "items"} · {formatRupees(cart.item_total)}
        </span>
        <span className="block truncate text-xs opacity-90">
          {cart.restaurant.name}
          {cart.members.length > 1 ? ` · ${cart.members.length} in squad` : ""}
          {myShare ? ` · your share ${formatRupees(myShare.pays)}` : ""}
          {cart.warning ? " · 🔴 check deadline" : ""}
        </span>
      </span>
      <span className="shrink-0 font-bold">View cart →</span>
    </Link>
  );
}
