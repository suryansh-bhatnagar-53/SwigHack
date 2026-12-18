// The host's final check before ordering (Phase 6): restaurant, where it goes, the squad deadline
// badge (live), who had what and pays what, and anyone whose money hasn't been received yet.
// This page is the ONLY place that places an order (it sends host_confirmed: true). The order is
// simulated: it is saved in our database and never sent to Swiggy. Payment is simulated too.
import { useState } from "react";
import { Link, useNavigate, useOutletContext } from "react-router";
import BillCard from "../components/cart/BillCard.jsx";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import DeadlineBadge from "../components/discovery/DeadlineBadge.jsx";
import { AlertIcon } from "../components/ui/Icons.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import { SkeletonCards } from "../components/ui/LoadState.jsx";
import VegDot from "../components/ui/VegDot.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart } from "../context/CartContext.jsx";
import { formatRupees } from "../lib/format.js";

const SWIGGY_MODES = ["live", "replay"];

export default function ConfirmOrderPage() {
  const { user, checking } = useAuth();
  const { cart, loaded, placeOrder } = useCart();
  const { health } = useOutletContext();
  const navigate = useNavigate();
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState("");

  if (checking) return <SkeletonCards count={2} />;
  if (!user) return <LoginPrompt emoji="🧾" text="Log in to place your order." />;
  if (placing) return <p className="py-12 text-center text-stone-500">Placing your order…</p>;
  if (!loaded) return <SkeletonCards count={2} />;
  if (!cart || cart.status !== "locked" || !cart.me.is_host) return <NothingToConfirm cart={cart} />;

  const r = cart.restaurant;
  const me = cart.me;
  const unpaid = cart.bill.shares.filter((s) => !s.settled);
  const isSquad = cart.members.length > 1;
  const onSwiggyData = SWIGGY_MODES.includes(health?.data_mode);

  async function place(anyway) {
    setPlacing(true);
    setError("");
    try {
      const order = await placeOrder(anyway);
      navigate(`/orders/${order.id}`, { replace: true });
    } catch (err) {
      setError(err.message); // e.g. the restaurant closed a moment ago
      setPlacing(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <Link to="/cart" className="inline-block text-sm font-semibold text-brand-600 hover:underline">
        ← Back to cart
      </Link>
      <h1 className="text-2xl font-extrabold">Confirm your order</h1>

      <section className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
        <div className="grid h-14 w-14 shrink-0 place-items-center rounded-xl bg-brand-50 text-3xl" aria-hidden="true">
          {r.emoji}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-lg font-extrabold">{r.name}</p>
          <p className="text-sm text-stone-600">
            📍 To {cart.delivery_label} · {r.eta_label}
          </p>
          {cart.group_deadline ? (
            <p className="text-xs text-stone-500">
              ⏰ {isSquad ? "Squad deadline" : "Deadline"} {cart.group_deadline.deadline.due_label} ·{" "}
              {cart.group_deadline.name}'s ({cart.group_deadline.deadline.label})
            </p>
          ) : (
            <p className="text-xs text-stone-500">No deadline set</p>
          )}
          {r.is_open && <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-1" />}
        </div>
      </section>

      {cart.warning && (
        <p className="flex items-start gap-2 rounded-2xl bg-red-50 px-3 py-2 text-sm font-medium text-red-800 ring-1 ring-red-200" role="alert">
          <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" /> {cart.warning}
        </p>
      )}

      <section className="rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200" aria-label="Who had what">
        {cart.members.map((member) => (
          <PersonLine
            key={member.user_id}
            member={member}
            items={cart.items.filter((i) => i.added_by_id === member.user_id || i.shared_with.includes(member.user_id))}
            pays={cart.bill.shares.find((s) => s.user_id === member.user_id)?.pays ?? 0}
          />
        ))}
      </section>

      <BillCard bill={cart.bill} isSquad={false} />

      {unpaid.length > 0 && (
        <div className="rounded-2xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200" role="alert">
          <p className="font-bold">⚠️ Not received yet</p>
          <ul className="mt-1 list-inside list-disc">
            {unpaid.map((s) => (
              <li key={s.user_id}>
                {s.name}: {formatRupees(s.pays)}
              </li>
            ))}
          </ul>
          <p className="mt-2">If you place it anyway, you cover their share until they pay you.</p>
        </div>
      )}

      <div className="space-y-2 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
        {me.can_order ? (
          <button
            onClick={() => place(false)}
            className="w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600"
          >
            Place order · {formatRupees(cart.bill.total)}
          </button>
        ) : me.can_order_anyway ? (
          <button
            onClick={() => place(true)}
            className="w-full rounded-xl border-2 border-amber-400 bg-amber-50 py-3 font-semibold text-amber-900 hover:bg-amber-100"
          >
            ⚠️ Place anyway · {formatRupees(cart.bill.total)}
          </button>
        ) : (
          <p className="rounded-xl bg-stone-100 px-3 py-2 text-sm text-stone-700">{me.order_blocked_reason}</p>
        )}
        {error && (
          <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {error}
          </p>
        )}
        <p className="text-center text-xs font-semibold text-stone-500">
          {onSwiggyData ? "Simulated order — not sent to Swiggy" : "Simulated order: nothing real is ordered"} ·
          Payment simulated for prototype
        </p>
      </div>
    </div>
  );
}

/** One person: their dishes (a shared dish shows for everyone splitting it) and what they pay. */
function PersonLine({ member, items, pays }) {
  return (
    <div className="border-b border-stone-100 py-3 last:border-0">
      <div className="flex items-center gap-3">
        <Avatar name={member.name} />
        <p className="min-w-0 flex-1 font-bold">
          {member.name}
          {member.is_me && <span className="font-medium text-stone-500"> (you)</span>}
          {member.is_host && <span className="font-medium text-stone-500"> · host</span>}
        </p>
        <p className="shrink-0 font-bold tabular-nums">{formatRupees(pays)}</p>
      </div>
      {items.length === 0 ? (
        <p className="mt-1 pl-12 text-sm text-stone-400">Nothing for them this time.</p>
      ) : (
        <ul className="mt-1 space-y-0.5 pl-12 text-sm">
          {items.map((item) => (
            <li key={item.id} className="flex items-center gap-2">
              <VegDot isVeg={item.is_veg} />
              <span>
                {item.name} × {item.quantity}
                {item.is_shared && <span className="text-xs text-brand-700"> · split {item.shared_with.length} ways</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function NothingToConfirm({ cart }) {
  let text = "You don't have a cart to order.";
  if (cart && !cart.me.is_host) text = `Only ${cart.host_name}, the host, can place this order.`;
  else if (cart) text = "Lock the cart first, so nobody changes it while you order.";
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        🧾
      </div>
      <p className="mt-3 text-stone-600">{text}</p>
      <Link to="/cart" className="mt-4 inline-block rounded-xl bg-brand-500 px-5 py-2.5 font-semibold text-white hover:bg-brand-600">
        Go to cart
      </Link>
    </div>
  );
}
