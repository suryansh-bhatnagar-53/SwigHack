// The squad/cart panel on wide screens (lg = 1024px+), beside the restaurant list and the menu.
// A short summary of CartContext's cart; the full cart is on /cart.
import { Link, useLocation } from "react-router";
import { useAuth } from "../../context/AuthContext.jsx";
import { useCart } from "../../context/CartContext.jsx";
import { formatRupees } from "../../lib/format.js";
import DeadlineBadge from "../discovery/DeadlineBadge.jsx";
import BudgetNote from "./BudgetNote.jsx";
import { AlertIcon, ClockIcon } from "../ui/Icons.jsx";

const PANEL = "rounded-2xl bg-white p-4 text-sm shadow-sm ring-1 ring-stone-200";
const PAY_LABEL = { pending: "to pay", marked_paid: "marked paid", received: "paid ✓" };

/** Show the panel only while I'm logged in AND have a cart or squad with a restaurant. Otherwise
 * ("Your cart is empty", "Log in", a lobby still planning) the page gives that width to the restaurants
 * (asked 18 Dec); lobby news goes to the bell + the red count on "Squad" instead. */
export function useShowCartPanel() {
  const { user } = useAuth();
  const { cart } = useCart();
  return Boolean(user && cart && cart.status !== "lobby");
}

export default function CartSidebar() {
  const { user } = useAuth();
  const { cart } = useCart();
  const { pathname } = useLocation();

  if (!user) {
    return (
      <div className={PANEL}>
        <p className="font-bold">Your squad & cart</p>
        <p className="mt-1 text-stone-500">Log in to add dishes, start a group order or join your friends.</p>
        <Link
          to={`/login?next=${encodeURIComponent(pathname)}`}
          className="mt-3 inline-block rounded-xl bg-brand-500 px-4 py-2 font-semibold text-white hover:bg-brand-600"
        >
          Log in
        </Link>
      </div>
    );
  }

  if (!cart) {
    return (
      <div className={PANEL}>
        <p className="font-bold">Your cart is empty</p>
        <p className="mt-1 text-stone-500">Tap ADD on any dish, or join your squad with their code.</p>
        <Link to="/squad" className="mt-2 inline-block font-semibold text-brand-600 hover:underline">
          Join a squad →
        </Link>
      </div>
    );
  }

  if (cart.status === "lobby") {
    // Phase 6.7: a squad still planning has no restaurant or dishes yet.
    return (
      <div className={PANEL}>
        <p className="font-bold">Planning with {cart.host_name}'s squad</p>
        <p className="mt-1 text-stone-500">
          {cart.lobby.ready_count} of {cart.members.length} ready · to {cart.delivery_label}
        </p>
        {cart.lobby.plan?.options.length > 0 && (
          <p className="mt-1 font-semibold text-brand-700">
            Plan ready: {cart.lobby.plan.options.length} {cart.lobby.plan.options.length === 1 ? "option" : "options"}
          </p>
        )}
        <Link to="/squad" className="mt-3 block rounded-xl bg-brand-500 py-2 text-center font-semibold text-white hover:bg-brand-600">
          Open the squad
        </Link>
      </div>
    );
  }

  const r = cart.restaurant;
  const owner = cart.group_deadline;
  const myShare = cart.bill?.shares.find((s) => s.is_me);

  return (
    <div className={PANEL}>
      <div className="flex items-center gap-2">
        <span className="text-2xl" aria-hidden="true">
          {r.emoji}
        </span>
        <div className="min-w-0 flex-1">
          <Link to={`/restaurant/${r.id}`} className="block truncate font-bold hover:underline">
            {r.name}
          </Link>
          <p className="text-xs text-stone-500">
            {cart.members.length > 1 ? `${cart.host_name}'s squad · ${cart.members.length} people` : "Solo cart"}
            {cart.status === "locked" && " · locked"}
          </p>
        </div>
      </div>

      {owner && (
        <p className="mt-3 flex items-center gap-1.5 text-xs text-stone-600">
          <ClockIcon className="h-3.5 w-3.5 shrink-0 text-stone-500" /> By {owner.deadline.due_label} · set by {owner.name} ({owner.deadline.label})
        </p>
      )}
      {r.is_open && <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-1" />}
      {cart.warning && (
        <p className="mt-2 flex items-start gap-1.5 rounded-lg bg-red-50 px-2 py-1.5 text-xs font-medium text-red-800" role="alert">
          <AlertIcon className="mt-px h-3.5 w-3.5 shrink-0" /> {cart.warning}
        </p>
      )}

      <ul className="mt-3 space-y-1.5 border-t border-stone-100 pt-3">
        {cart.items.length === 0 && <li className="text-stone-400">No dishes yet.</li>}
        {cart.items.map((item) => (
          <li key={item.id} className="flex gap-2">
            <span className="min-w-0 flex-1">
              <span className="block truncate">
                {item.name} × {item.quantity}
              </span>
              <span className="block text-xs text-stone-500">
                {item.is_mine ? "You" : item.added_by_name}
                {item.is_shared && ` · split ${item.shared_with.length} ways`}
              </span>
            </span>
            <span className="shrink-0 font-semibold">{formatRupees(item.line_total)}</span>
          </li>
        ))}
      </ul>

      <div className="mt-3 flex justify-between border-t border-stone-100 pt-3 font-bold">
        <span>Item total</span>
        <span>{formatRupees(cart.item_total)}</span>
      </div>
      {cart.bill && (
        <div className="mt-1 flex justify-between text-stone-600">
          <span>Total with fees{cart.bill.frozen ? "" : " (estimate)"}</span>
          <span className="font-semibold">{formatRupees(cart.bill.total)}</span>
        </div>
      )}
      {myShare && cart.members.length > 1 && (
        <div className="mt-1 flex justify-between font-semibold text-brand-700">
          <span>
            Your share
            {!myShare.is_host && cart.status === "locked" && myShare.pays > 0 && ` · ${PAY_LABEL[myShare.pay_status]}`}
          </span>
          <span>{formatRupees(myShare.pays)}</span>
        </div>
      )}
      <Link to="/cart" className="mt-3 block rounded-xl bg-brand-500 py-2 text-center font-semibold text-white hover:bg-brand-600">
        Open cart
      </Link>
      <BudgetNote cart={cart} className="mt-2 text-xs" />
      {cart.planned_in_label && <p className="mt-2 text-center text-xs font-semibold text-brand-700">{cart.planned_in_label}</p>}
      {cart.status === "open" && cart.mode === "group" && (
        <Link to="/squad" className="mt-2 block text-center text-xs font-semibold text-brand-600 hover:underline">
          Invite code {cart.code}
        </Link>
      )}
    </div>
  );
}
