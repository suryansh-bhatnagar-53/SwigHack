// My cart (solo or squad): items grouped by who added them, the squad deadline, the bill,
// settling up (squads), and the host's lock / unlock / order / cancel buttons.
// Updates by itself every 2.5 s (CartContext polls). When the host places the order, everyone
// on this page moves to its tracking screen (useFollowOrder).
// Buttons only show what cart.me says I may do; the server checks every rule again anyway.
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import BillCard from "../components/cart/BillCard.jsx";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import PayPanel from "../components/cart/PayPanel.jsx";
import ShareSheet from "../components/cart/ShareSheet.jsx";
import SquadDeadline from "../components/cart/SquadDeadline.jsx";
import SquadDeliverySpot from "../components/cart/SquadDeliverySpot.jsx";
import BudgetNote from "../components/cart/BudgetNote.jsx";
import { ChatButton, ChatSide } from "../components/chat/ChatDock.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import { SkeletonCards } from "../components/ui/LoadState.jsx";
import VegDot from "../components/ui/VegDot.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart, useFollowOrder } from "../context/CartContext.jsx";
import { formatRupees } from "../lib/format.js";

export default function CartPage() {
  const { user, checking } = useAuth();
  const { cart, loaded, pollError } = useCart();
  const [sharing, setSharing] = useState(null); // the item whose "Split" sheet is open
  useFollowOrder();

  if (checking) return <SkeletonCards count={2} />;
  if (!user) return <LoginPrompt emoji="🛒" text="Log in to see your cart." />;
  if (!loaded) return <SkeletonCards count={2} />;
  if (!cart) return <EmptyCart />;
  if (cart.status === "lobby") return <StillPlanning cart={cart} />;

  const r = cart.restaurant;
  const isSquad = cart.members.length > 1;

  return (
    // Squads: the squad chat beside the cart (1280px+) or a "Squad chat" row under the header.
    <ChatSide code={cart.code}>
      <div className="mx-auto max-w-2xl space-y-3">
        <header className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-xl bg-brand-50 text-3xl" aria-hidden="true">
            {r.emoji}
          </div>
          <div className="min-w-0 flex-1">
            <Link to={`/restaurant/${r.id}`} className="block truncate text-lg font-extrabold hover:underline">
              {r.name}
            </Link>
            <p className="truncate text-sm text-stone-500">
              To {cart.delivery_label} · {r.eta_label}
            </p>
            {isSquad || cart.mode === "group" ? (
              <Link to="/squad" className="text-sm font-semibold text-brand-600 hover:underline">
                👥 {cart.host_name}'s squad · code {cart.code} · {cart.members.length}{" "}
                {cart.members.length === 1 ? "person" : "people"}
              </Link>
            ) : (
              <p className="text-sm text-stone-500">Solo cart</p>
            )}
          </div>
          <StatusPill status={cart.status} />
        </header>

        <ChatButton code={cart.code} />

        {cart.planned_in_label && (
          // Phase 6.7 measurement: squad lobby started -> cart first locked
          <p className="rounded-xl bg-brand-50 px-3 py-2 text-center text-sm font-semibold text-brand-700">
            ⏱️ {cart.planned_in_label}
          </p>
        )}

        {pollError && (
          <p className="rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">
            Couldn't refresh ({pollError}). Showing the cart from {cart.now_label}.
          </p>
        )}

        <BudgetNote cart={cart} />
        {cart.mode === "group" && <SquadDeliverySpot cart={cart} />}
        <SquadDeadline cart={cart} />

        {cart.members.map((member) => (
          <MemberItems
            key={member.user_id}
            member={member}
            items={cart.items.filter((item) => item.added_by_id === member.user_id)}
            canEdit={cart.me.can_edit_items}
            canShare={isSquad}
            onShare={setSharing}
          />
        ))}

        {cart.bill ? (
          <BillCard bill={cart.bill} isSquad={isSquad} />
        ) : (
          <p className="rounded-2xl bg-white p-4 text-sm text-stone-500 shadow-sm ring-1 ring-stone-200">
            Add dishes to see the bill.
          </p>
        )}

        {/* Solo carts have no one to pay; squads settle up with the host. */}
        {isSquad && cart.bill && <PayPanel cart={cart} />}

        <CartActions cart={cart} />

        {sharing && (
          <ShareSheet
            item={cart.items.find((i) => i.id === sharing.id) ?? sharing}
            members={cart.members}
            onClose={() => setSharing(null)}
          />
        )}
      </div>
    </ChatSide>
  );
}

function EmptyCart() {
  // (An order still on its way shows in the "🛵 on the way" bar, on every page.)
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        🛒
      </div>
      <h1 className="mt-3 text-xl font-bold">Your cart is empty</h1>
      <p className="mt-1 text-stone-500">Tap ADD on any dish, or join your squad's cart with their code.</p>
      <div className="mt-4 flex justify-center gap-2">
        <Link to="/" className="rounded-xl bg-brand-500 px-4 py-2 font-semibold text-white hover:bg-brand-600">
          Browse restaurants
        </Link>
        <Link to="/squad" className="rounded-xl border border-stone-300 px-4 py-2 font-semibold text-stone-700 hover:bg-stone-50">
          Join a squad
        </Link>
      </div>
    </div>
  );
}

/** A squad lobby has no restaurant or dishes yet: the planning happens on /squad. */
function StillPlanning({ cart }) {
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        ✨
      </div>
      <h1 className="mt-3 text-xl font-bold">Your squad is still planning</h1>
      <p className="mt-1 text-stone-500">
        {cart.host_name}'s squad hasn't picked a restaurant yet. Dishes appear here once the host picks a plan.
      </p>
      <Link to="/squad" className="mt-4 inline-block rounded-xl bg-brand-500 px-4 py-2 font-semibold text-white hover:bg-brand-600">
        Open the squad
      </Link>
    </div>
  );
}

function StatusPill({ status }) {
  const locked = status === "locked";
  return (
    <span
      className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-bold ${
        locked ? "bg-stone-800 text-white" : "bg-green-50 text-green-800 ring-1 ring-green-200"
      }`}
    >
      {locked ? "🔒 Locked" : "Open"}
    </span>
  );
}

/** One person's part of the cart: their name, then the dishes they added. */
function MemberItems({ member, items, canEdit, canShare, onShare }) {
  return (
    <section className="rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200">
      <div className="flex items-center gap-3 border-b border-stone-100 py-3">
        <Avatar name={member.name} />
        <div className="min-w-0 flex-1">
          <p className="font-bold">
            {member.name}
            {member.is_me && <span className="font-medium text-stone-500"> (you)</span>}
            {member.is_host && (
              <span className="ml-2 rounded-full bg-brand-50 px-2 py-0.5 text-xs font-bold text-brand-700">Host</span>
            )}
          </p>
          <p className="truncate text-xs text-stone-500">
            {member.deadline ? `Needs it by ${member.deadline.due_label} · ${member.deadline.label}` : "No deadline"}
          </p>
        </div>
        <p className="shrink-0 text-sm font-semibold">{formatRupees(member.added_total)}</p>
      </div>
      {items.length === 0 ? (
        <p className="py-3 text-sm text-stone-400">Nothing added yet.</p>
      ) : (
        items.map((item) => (
          <ItemLine key={item.id} item={item} canEdit={canEdit && item.is_mine} canShare={canShare} onShare={onShare} />
        ))
      )}
    </section>
  );
}

function ItemLine({ item, canEdit, canShare, onShare }) {
  const { setQuantity, removeItem } = useCart();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="border-b border-stone-100 py-3 last:border-0">
      <div className="flex items-start gap-2">
        <VegDot isVeg={item.is_veg} className="mt-1" />
        <div className="min-w-0 flex-1">
          <p className="font-medium">{item.name}</p>
          <p className="text-xs text-stone-500">
            {formatRupees(item.price)} × {item.quantity}
          </p>
          {item.is_shared && (
            <p className="mt-0.5 text-xs font-semibold text-brand-700">
              🤝 Split {item.shared_with_names.length} ways: {item.shared_with_names.join(", ")}
            </p>
          )}
        </div>
        <p className="shrink-0 font-semibold">{formatRupees(item.line_total)}</p>
      </div>

      {canEdit && (
        <div className="mt-2 flex flex-wrap items-center gap-2 pl-5">
          <div className="flex h-8 items-center rounded-lg border border-brand-500 text-sm font-extrabold text-brand-600">
            <button
              aria-label={`One less ${item.name}`}
              disabled={busy}
              onClick={() => run(() => (item.quantity > 1 ? setQuantity(item, item.quantity - 1) : removeItem(item)))}
              className="h-full w-8 disabled:opacity-50"
            >
              −
            </button>
            <span className="w-6 text-center">{item.quantity}</span>
            <button
              aria-label={`One more ${item.name}`}
              disabled={busy || item.quantity >= 20}
              onClick={() => run(() => setQuantity(item, item.quantity + 1))}
              className="h-full w-8 disabled:opacity-50"
            >
              +
            </button>
          </div>
          {canShare && (
            <button
              onClick={() => onShare(item)}
              className="h-8 rounded-lg px-3 text-sm font-semibold text-brand-600 ring-1 ring-stone-200 hover:bg-brand-50"
            >
              🤝 {item.is_shared ? "Change split" : "Split"}
            </button>
          )}
          <button
            onClick={() => run(() => removeItem(item))}
            disabled={busy}
            className="h-8 rounded-lg px-3 text-sm font-semibold text-stone-500 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50"
          >
            Remove
          </button>
        </div>
      )}
      {error && (
        <p className="mt-1 pl-5 text-xs font-semibold text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

/** Host: lock / unlock / place order (on the confirm page) / cancel. Member: leave. */
function CartActions({ cart }) {
  const { lock, unlock, leave, cancel } = useCart();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const me = cart.me;

  async function run(action, question) {
    if (question && !window.confirm(question)) return; // Phase 7: our own dialog instead
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const primary = "w-full rounded-xl bg-brand-500 py-3 font-semibold text-white hover:bg-brand-600 disabled:cursor-not-allowed disabled:opacity-50";
  const secondary =
    "w-full rounded-xl border border-stone-300 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50 disabled:opacity-50";

  return (
    <div className="space-y-2 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      {me.is_host ? (
        <>
          {cart.status === "open" ? (
            <>
              <button onClick={() => run(lock)} disabled={busy || !me.can_lock} className={primary}>
                🔒 Lock cart
              </button>
              <p className="text-center text-xs text-stone-500">
                {me.lock_blocked_reason ?? "Locking stops changes, so you can order what everyone sees."}
              </p>
            </>
          ) : (
            <>
              {/* The order is placed on the final confirm screen, never straight from here. */}
              <button
                onClick={() => navigate("/cart/confirm")}
                disabled={busy || !(me.can_order || me.can_order_anyway)}
                className={primary}
              >
                Review and place order →
              </button>
              <p className="text-center text-xs text-stone-500">
                {me.order_blocked_reason ??
                  (cart.members.length > 1 ? "Everyone has paid you. " : "") +
                    "The order is simulated: nothing real is ordered or paid."}
              </p>
              <button onClick={() => run(unlock)} disabled={busy || !me.can_unlock} className={secondary}>
                🔓 Unlock so people can change items
              </button>
            </>
          )}
          {me.can_cancel && (
            <button
              onClick={() =>
                run(cancel, cart.members.length > 1 ? "Cancel this cart for the whole squad?" : "Empty and cancel this cart?")
              }
              disabled={busy}
              className="w-full py-1 text-sm font-semibold text-red-700 hover:underline"
            >
              Cancel cart
            </button>
          )}
        </>
      ) : (
        <>
          {cart.status === "locked" && (
            <p className="rounded-xl bg-stone-100 px-3 py-2 text-sm text-stone-700">
              🔒 {cart.host_name} has locked the cart and is about to order.
            </p>
          )}
          {me.can_leave ? (
            <button onClick={() => run(leave, `Leave ${cart.host_name}'s squad? Your items will be removed.`)} disabled={busy} className={secondary}>
              Leave squad
            </button>
          ) : (
            <p className="text-center text-xs text-stone-500">{me.leave_blocked_reason}</p>
          )}
        </>
      )}
      {error && (
        <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
