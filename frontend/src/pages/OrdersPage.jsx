// Order history (Phase 6): every order from a squad I was in, newest first, with what I paid.
// Refreshes every 2.5 s while one is still on its way, so its status label keeps up.
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router";
import { apiGet } from "../api/client.js";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { POLL_MS } from "../context/CartContext.jsx";
import { formatRupees } from "../lib/format.js";

export default function OrdersPage() {
  const { user, checking } = useAuth();
  const [orders, setOrders] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setOrders(await apiGet("/api/orders"));
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const anyOnTheWay = orders?.some((o) => !o.delivered) ?? false;
  useEffect(() => {
    if (!user) return;
    load();
    if (!anyOnTheWay) return;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [user, load, anyOnTheWay]);

  if (checking) return <SkeletonCards count={3} />;
  if (!user) return <LoginPrompt emoji="🧾" text="Log in to see your orders." />;
  if (!orders) return error ? <ErrorBox message={error} onRetry={load} /> : <SkeletonCards count={3} />;

  if (orders.length === 0) {
    return (
      <div className="mx-auto max-w-md py-12 text-center">
        <div className="text-5xl" aria-hidden="true">
          🧾
        </div>
        <h1 className="mt-3 text-xl font-bold">No orders yet</h1>
        <p className="mt-1 text-stone-500">Orders from you and your squads show up here.</p>
        <Link to="/" className="mt-4 inline-block rounded-xl bg-brand-500 px-4 py-2 font-semibold text-white hover:bg-brand-600">
          Browse restaurants
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <h1 className="text-2xl font-extrabold">Your orders</h1>
      <ul className="space-y-3">
        {orders.map((o) => (
          <li key={o.id}>
            <Link
              to={`/orders/${o.id}`}
              className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200 hover:ring-brand-300"
            >
              <div className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-brand-50 text-2xl" aria-hidden="true">
                {o.restaurant_emoji}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate font-bold">{o.restaurant_name}</p>
                <p className="text-xs text-stone-500">
                  {o.placed_label} · {o.people_count > 1 ? `Squad of ${o.people_count}` : "Solo"}
                </p>
                <p className={`text-xs font-semibold ${o.delivered ? "text-green-700" : "text-brand-700"}`}>
                  {o.delivered ? "✓" : "🛵"} {o.status_label}
                  {o.planned_in_label && <span className="font-medium text-stone-500"> · ⏱️ {o.planned_in_label}</span>}
                </p>
              </div>
              <div className="shrink-0 text-right">
                <p className="font-bold tabular-nums">{formatRupees(o.total)}</p>
                {o.people_count > 1 && <p className="text-xs text-stone-500 tabular-nums">you: {formatRupees(o.my_share)}</p>}
              </div>
            </Link>
          </li>
        ))}
      </ul>
      <p className="text-center text-xs text-stone-500">All orders are simulated for this prototype.</p>
    </div>
  );
}
