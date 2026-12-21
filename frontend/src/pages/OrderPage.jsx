// Tracking one order: a map with the road route and a SIMULATED rider (components/order/TrackingMap),
// and the order's status, ETA, deadline line, stages, rider card and who had what.
// Phones: the map on top and a sheet you can drag (collapsed / half / full). md+: map | details.
// Every number and word comes from the server (the delivery is simulated at DEMO_SPEED); the page
// polls every 2.5 s until it is delivered and only draws.
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { apiGet } from "../api/client.js";
import LoginPrompt from "../components/cart/LoginPrompt.jsx";
import { ChatButton } from "../components/chat/ChatDock.jsx";
import EtaBreakdown from "../components/discovery/EtaBreakdown.jsx";
import { StatusDot } from "../components/discovery/DeadlineBadge.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import { PhoneIcon, ScooterIcon, TargetIcon } from "../components/ui/Icons.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import VegDot from "../components/ui/VegDot.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { POLL_MS } from "../context/CartContext.jsx";
import { formatPaise, formatRupees } from "../lib/format.js";

// Leaflet is only downloaded when a tracking page opens (like the location picker's map).
const TrackingMap = lazy(() => import("../components/order/TrackingMap.jsx"));

// Phone sheet: how much of the screen the MAP takes in each position.
const SHEET = { collapsed: 72, half: 58, full: 24 }; // % of the viewport height
const SHEET_ORDER = ["collapsed", "half", "full"];
const PHONE_QUERY = "(max-width: 767px)"; // below Tailwind's md

function useIsPhone() {
  const [isPhone, setIsPhone] = useState(() => window.matchMedia(PHONE_QUERY).matches);
  useEffect(() => {
    const query = window.matchMedia(PHONE_QUERY);
    const update = () => setIsPhone(query.matches);
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return isPhone;
}

export default function OrderPage() {
  const { id } = useParams();
  const { user, checking } = useAuth();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState(null); // {message, notFound}
  const [follow, setFollow] = useState(false);
  const [sheet, setSheet] = useState("half");
  const isPhone = useIsPhone();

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

  const hasRoute = Boolean(order.route && order.restaurant_point);

  return (
    // Phones: edge to edge under the top bar. md+: two columns; the map stays put while details scroll.
    <div className="-mx-4 -mt-4 md:mx-0 md:mt-0 md:grid md:grid-cols-2 md:items-start md:gap-4 lg:grid-cols-[minmax(0,1fr)_380px] xl:grid-cols-[minmax(0,1fr)_440px]">
      <div
        className="relative isolate overflow-hidden transition-[height] duration-300 md:sticky md:top-24 md:h-[calc(100dvh-8rem)] md:min-h-[420px] md:rounded-2xl md:ring-1 md:ring-stone-200"
        style={isPhone ? { height: `${SHEET[sheet]}dvh` } : undefined}
      >
        <Suspense fallback={<div className="h-full w-full animate-pulse bg-stone-100" />}>
          <TrackingMap order={order} follow={follow && hasRoute} sizeKey={`${sheet}-${isPhone}`} />
        </Suspense>

        {/* Map chips: always say the rider is simulated */}
        <div className="pointer-events-none absolute top-3 left-3 z-[1000] flex flex-wrap gap-1.5">
          {hasRoute && <Chip>Simulated rider</Chip>}
          {hasRoute && order.route_source === "straight" && <Chip>Approximate route</Chip>}
        </div>
        {hasRoute && !order.delivered && (
          <button
            onClick={() => setFollow(!follow)}
            aria-pressed={follow}
            className={`absolute top-3 right-3 z-[1000] flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold shadow ${
              follow ? "bg-brand-500 text-white" : "bg-white text-stone-700 ring-1 ring-stone-200"
            }`}
          >
            <TargetIcon className="h-4 w-4" /> Follow rider
          </button>
        )}
        {!hasRoute && (
          <p className="absolute inset-x-3 top-3 z-[1000] rounded-xl bg-white/95 px-3 py-2 text-xs text-stone-700 shadow ring-1 ring-stone-200">
            Swiggy doesn't share restaurant locations, so the rider can't be shown on the map. Times are Swiggy's estimate.
          </p>
        )}
      </div>

      <Sheet sheet={sheet} setSheet={setSheet}>
        <Details order={order} error={error} />
      </Sheet>
    </div>
  );
}

function Chip({ children }) {
  return (
    <span className="rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-stone-700 shadow ring-1 ring-stone-200">
      {children}
    </span>
  );
}

/** Phones: a sheet over the bottom of the map; drag (or tap) its handle for collapsed / half / full.
 *  md+: just the right-hand column. */
function Sheet({ sheet, setSheet, children }) {
  const drag = useRef(null);

  function onPointerDown(event) {
    drag.current = { y: event.clientY };
    event.currentTarget.setPointerCapture(event.pointerId);
  }
  function onPointerUp(event) {
    if (!drag.current) return;
    const moved = event.clientY - drag.current.y; // down = a bigger map
    drag.current = null;
    const at = SHEET_ORDER.indexOf(sheet);
    if (Math.abs(moved) < 8) setSheet(SHEET_ORDER[(at + 1) % SHEET_ORDER.length]); // a tap: the next position
    else if (moved < 0) setSheet(SHEET_ORDER[Math.min(at + 1, SHEET_ORDER.length - 1)]); // up: more sheet
    else setSheet(SHEET_ORDER[Math.max(at - 1, 0)]);
  }

  return (
    <div className="relative z-10 -mt-5 rounded-t-3xl bg-stone-50 px-4 pt-1 shadow-[0_-8px_24px_-12px_rgba(0,0,0,0.25)] md:mt-0 md:rounded-none md:bg-transparent md:px-0 md:pt-0 md:shadow-none">
      <button
        className="mx-auto mb-1 block touch-none px-6 py-2.5 md:hidden"
        onPointerDown={onPointerDown}
        onPointerUp={onPointerUp}
        aria-label={`Order details (${sheet}). Drag or tap to resize.`}
      >
        <span className="block h-1.5 w-12 rounded-full bg-stone-300" />
      </button>
      {children}
    </div>
  );
}

function Details({ order, error }) {
  return (
    <div className="space-y-3 pb-4">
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
        <ol className="mt-3 space-y-1.5">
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
        <p className="mt-3 text-xs text-stone-500">{order.speed_label}</p>
      </section>

      {/* Squads: the chat stays open until 2 hours after delivery ("Where's the rider?"). Always a
          sheet here: the map and these details already fill the screen. */}
      <ChatButton code={order.cart_code} always />

      {/* The rider is simulated: no name, no phone number, and the call button is off. */}
      <section className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200" aria-label="Rider">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
          <ScooterIcon className="h-6 w-6" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-bold">Demo rider</p>
          <p className="text-xs text-stone-500">Simulated · not a real delivery partner</p>
        </div>
        <span title="Simulated for prototype">
          <button
            disabled
            className="grid h-10 w-10 cursor-not-allowed place-items-center rounded-full border border-stone-200 text-stone-300"
            aria-label="Call rider (simulated for prototype)"
          >
            <PhoneIcon className="h-5 w-5" />
          </button>
        </span>
      </section>

      <section className="rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200" aria-label="Who had what">
        <div className="border-b border-stone-100 py-3">
          <h2 className="font-bold">
            {order.restaurant_emoji} {order.restaurant_name}
          </h2>
          <p className="text-xs text-stone-500">
            To {order.delivery_label} · placed {order.placed_label} · {order.simulated_label}
          </p>
        </div>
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
                {/* settled comes only for me, or for everyone if I'm the host (null otherwise) */}
                {!p.is_host && order.people.length > 1 && p.settled != null && (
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
          {order.planned_in_label}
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
