// Tracking one order (Phase 6): stages, the rider on the route, ETA, the deadline line, and who
// had what. Every squad member sees the same screen. Polls every 2.5 s until it is delivered.
// All numbers and words come from the server (the delivery is simulated at DEMO_SPEED).
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { apiGet } from "../api/client.js";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import RouteMap from "../components/order/RouteMap.jsx";
import EtaBreakdown from "../components/discovery/EtaBreakdown.jsx";
import { StatusDot } from "../components/discovery/DeadlineBadge.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import VegDot from "../components/ui/VegDot.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { POLL_MS } from "../context/CartContext.jsx";
import { formatPaise, formatRupees } from "../lib/format.js";

export default function OrderPage() {
  const { id } = useParams();
  const { user, checking } = useAuth();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState(null); // {message, notFound}

  const load = useCallback(async () => {
    try {
      setOrder(await apiGet(`/api/orders/${encodeURIComponent(id)}`));
      setError(null);
    } catch (err) {
      setError({ message: err.message, notFound: err.status === 404 });
    }
  }, [id]);

  const delivered = order?.delivered ?? false;
  useEffect(() => {
    if (!user) return;
    load();
    if (delivered) return; // nothing moves any more: stop polling
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [user, load, delivered]);

  if (checking) return <SkeletonCards count={2} />;
  if (!user) return <LoginPrompt emoji="🛵" text="Log in to track your order." />;
  if (error?.notFound) return <NotFound />;
  if (!order) return error ? <ErrorBox message={error.message} onRetry={load} /> : <SkeletonCards count={2} />;

  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <header className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
        <div className="grid h-14 w-14 shrink-0 place-items-center rounded-xl bg-brand-50 text-3xl" aria-hidden="true">
          {order.restaurant_emoji}
        </div>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-lg font-extrabold">{order.restaurant_name}</h1>
          <p className="truncate text-sm text-stone-500">
            To {order.delivery_label} · placed {order.placed_label}
          </p>
          <p className="text-xs font-semibold text-stone-500">{order.simulated_label}</p>
        </div>
      </header>

      {error && (
        <p className="rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">
          Couldn't refresh ({error.message}). Showing the last update.
        </p>
      )}

      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200" aria-live="polite">
        <p className="text-sm font-semibold text-brand-700">{order.stage_label}</p>
        <p className="text-2xl font-extrabold">
          {order.delivered ? `Delivered at ${order.arrive_label}` : `ETA ${order.eta_label} · arrives ${order.arrive_label}`}
        </p>
        {order.deadline_note && (
          <p className={`mt-1 flex items-center gap-2 text-sm font-semibold ${order.deadline_late ? "text-red-700" : "text-green-800"}`}>
            <StatusDot badge={order.deadline_late ? "late" : "ok"} /> {order.delivered ? "Arrived" : "Arrives"} {order.deadline_note}
          </p>
        )}
        <EtaBreakdown breakdown={order.eta_breakdown} className="mt-1" />
        <div className="mt-3">
          <RouteMap progress={order.progress} stage={order.stage} restaurantEmoji={order.restaurant_emoji} />
        </div>
        <ol className="mt-2 space-y-1.5">
          {order.stages.map((s) => (
            <li key={s.key} className="flex items-center gap-2 text-sm">
              <span
                className={`grid h-5 w-5 shrink-0 place-items-center rounded-full text-xs font-bold ${
                  s.state === "done"
                    ? "bg-brand-500 text-white"
                    : s.state === "now"
                      ? "bg-brand-50 text-brand-700 ring-2 ring-brand-500"
                      : "bg-stone-100 text-stone-400"
                }`}
                aria-hidden="true"
              >
                {s.state === "done" ? "✓" : ""}
              </span>
              <span className={s.state === "next" ? "text-stone-400" : s.state === "now" ? "font-bold" : "text-stone-700"}>
                {s.label}
              </span>
            </li>
          ))}
        </ol>
        <p className="mt-3 text-xs text-stone-500">⏩ {order.speed_label}</p>
      </section>

      <section className="rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200" aria-label="Who had what">
        <h2 className="border-b border-stone-100 py-3 font-bold">
          {order.mode === "group" ? "Who had what" : "Your order"}
        </h2>
        {order.people.map((p) => (
          <div key={p.user_id} className="border-b border-stone-100 py-3 last:border-0">
            <div className="flex items-center gap-3">
              <Avatar name={p.name} />
              <p className="min-w-0 flex-1 font-bold">
                {p.name}
                {p.is_me && <span className="font-medium text-stone-500"> (you)</span>}
                {p.is_host && <span className="font-medium text-stone-500"> · host</span>}
              </p>
              <p className="shrink-0 text-right">
                <span className="block font-bold tabular-nums">{formatRupees(p.pays)}</span>
                {!p.is_host && order.people.length > 1 && (
                  <span className={`block text-xs ${p.settled ? "text-green-700" : "text-amber-700"}`}>
                    {p.settled ? "paid ✓" : "owes the host"}
                  </span>
                )}
              </p>
            </div>
            {p.dishes.length > 0 && (
              <ul className="mt-1 space-y-0.5 pl-12 text-sm">
                {p.dishes.map((d, i) => (
                  <li key={i} className="flex items-center gap-2">
                    <VegDot isVeg={d.is_veg} />
                    <span>
                      {d.name} × {d.quantity}
                      {d.shared_with > 1 && <span className="text-xs text-brand-700"> · split {d.shared_with} ways</span>}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </section>

      <section className="rounded-2xl bg-white p-4 text-sm shadow-sm ring-1 ring-stone-200" aria-label="Bill">
        <dl className="space-y-1">
          {order.bill_lines.map((line) => (
            <div key={line.label} className="flex justify-between gap-3">
              <dt className="text-stone-600">{line.label}</dt>
              <dd className="tabular-nums">{formatPaise(line.paise, { sign: line.label === "Rounding" })}</dd>
            </div>
          ))}
          <div className="flex justify-between gap-3 border-t border-stone-200 pt-2 text-base font-extrabold">
            <dt>Total</dt>
            <dd className="tabular-nums">{formatRupees(order.total)}</dd>
          </div>
          {order.people.length > 1 && (
            <div className="flex justify-between gap-3 font-semibold text-brand-700">
              <dt>Your share</dt>
              <dd className="tabular-nums">{formatRupees(order.my_share)}</dd>
            </div>
          )}
        </dl>
        <p className="mt-3 text-xs text-stone-500">Payment simulated for prototype.</p>
      </section>

      {order.planned_in_label && (
        <p className="rounded-xl bg-brand-50 px-3 py-2 text-center text-sm font-semibold text-brand-700">
          ⏱️ {order.planned_in_label}
        </p>
      )}

      <div className="flex justify-center gap-4 pb-2 text-sm font-semibold">
        <Link to="/orders" className="text-brand-600 hover:underline">
          All orders
        </Link>
        <Link to="/" className="text-brand-600 hover:underline">
          Order something else
        </Link>
      </div>
    </div>
  );
}

function NotFound() {
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        🧾
      </div>
      <p className="mt-3 text-stone-600">We couldn't find that order. It may belong to another squad.</p>
      <Link to="/orders" className="mt-4 inline-block rounded-xl bg-brand-500 px-5 py-2.5 font-semibold text-white hover:bg-brand-600">
        Your orders
      </Link>
    </div>
  );
}
