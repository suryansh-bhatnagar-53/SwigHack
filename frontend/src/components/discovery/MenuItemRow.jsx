// One dish on a restaurant menu, with ADD (or − 2 + once it's in my cart), or "Sold out".
import { useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { useAuth } from "../../context/AuthContext.jsx";
import { useCart } from "../../context/CartContext.jsx";
import { formatRupees } from "../../lib/format.js";
import VegDot from "../ui/VegDot.jsx";

export default function MenuItemRow({ item, restaurant }) {
  const [error, setError] = useState("");

  return (
    <div className="flex gap-4 border-b border-stone-100 py-4 last:border-0">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <VegDot isVeg={item.is_veg} />
          {item.bestseller && <span className="text-xs font-bold text-brand-600">★ Bestseller</span>}
        </div>
        <h3 className="mt-1 font-semibold text-stone-800">{item.name}</h3>
        <p className="text-sm font-semibold">{formatRupees(item.price)}</p>
        {item.description && <p className="mt-1 text-sm text-stone-500">{item.description}</p>}
        {error && (
          <p className="mt-1 text-xs font-semibold text-red-700" role="alert">
            {error}
          </p>
        )}
      </div>

      <div className="flex w-24 shrink-0 flex-col items-center">
        <div
          className={`grid h-20 w-24 place-items-center rounded-xl bg-brand-50 text-4xl ${item.in_stock ? "" : "grayscale opacity-60"}`}
          aria-hidden="true"
        >
          {item.emoji}
        </div>
        <AddControl item={item} restaurant={restaurant} onError={setError} />
      </div>
    </div>
  );
}

const BOX = "-mt-4 flex h-9 w-24 items-center justify-center rounded-lg border bg-white text-sm font-extrabold shadow-sm";

function AddControl({ item, restaurant, onError }) {
  const { user } = useAuth();
  const { cart, addDish, askBeforeSwitching, setQuantity, removeItem } = useCart();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [busy, setBusy] = useState(false);

  const inThisCart = cart?.restaurant?.id === restaurant.id;
  // My own, unshared line of this dish (a shared line is changed from the cart page instead).
  const mine = inThisCart ? cart.items.find((i) => i.is_mine && i.menu_item_id === item.id && !i.is_shared) : null;

  async function run(action) {
    setBusy(true);
    onError("");
    try {
      await action();
    } catch (err) {
      onError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (inThisCart && !cart.me.can_edit_items) {
    return (
      <span className={`${BOX} border-stone-200 text-xs text-stone-500`} title="The host has locked the cart">
        🔒 Locked
      </span>
    );
  }

  // Sold out (the server refuses it too). If it's already in my cart, I can still remove it below.
  if (!item.in_stock && !mine) {
    return <span className={`${BOX} border-stone-200 text-xs text-stone-400`}>Sold out</span>;
  }

  if (mine) {
    return (
      <div className={`${BOX} justify-between border-brand-500 px-1 text-brand-600`}>
        <button
          aria-label={`One less ${item.name}`}
          disabled={busy}
          onClick={() => run(() => (mine.quantity > 1 ? setQuantity(mine, mine.quantity - 1) : removeItem(mine)))}
          className="h-full w-7 text-lg disabled:opacity-50"
        >
          −
        </button>
        <span aria-live="polite">{mine.quantity}</span>
        <button
          aria-label={`One more ${item.name}`}
          disabled={busy || mine.quantity >= 20 || !item.in_stock}
          onClick={() => run(() => addDish(restaurant, item.id))}
          className="h-full w-7 text-lg disabled:opacity-50"
        >
          +
        </button>
      </div>
    );
  }

  function add() {
    if (!user) {
      navigate(`/login?next=${encodeURIComponent(pathname)}`);
      return;
    }
    // If I have a cart from another restaurant, this asks "Discard it and start a new cart?" first.
    run(() => askBeforeSwitching((replace) => addDish(restaurant, item.id, replace), `start a new cart from ${restaurant.name}`));
  }

  return (
    <button
      onClick={add}
      disabled={busy}
      className={`${BOX} border-stone-200 px-6 text-brand-600 hover:bg-brand-50 disabled:opacity-60`}
    >
      {busy ? "…" : "ADD"}
    </button>
  );
}
