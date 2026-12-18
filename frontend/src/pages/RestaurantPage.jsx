// One restaurant: header (rating, ETA, cost, deadline badge, coupons), "Start Group Order",
// "Veg only", and the menu by section with ADD buttons. A badge says where the data comes from. Refetched every minute, like the home page, so the
// badge follows the clock. lg (1024px+): the cart sidebar on the right.
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { apiGet } from "../api/client.js";
import CartSidebar from "../components/cart/CartSidebar.jsx";
import DeadlineBadge from "../components/discovery/DeadlineBadge.jsx";
import DeadlineBar from "../components/discovery/DeadlineBar.jsx";
import MenuItemRow from "../components/discovery/MenuItemRow.jsx";
import RatingBadge from "../components/discovery/RatingBadge.jsx";
import Chip from "../components/ui/Chip.jsx";
import DataSourceBadge from "../components/ui/DataSourceBadge.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart, useSquadQuery } from "../context/CartContext.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { needByQuery, useNeedBy } from "../context/NeedByContext.jsx";
import { formatCount, formatKm, formatRupees } from "../lib/format.js";
import { useTick } from "../lib/useTick.js";

// Swiggy section names have spaces and symbols ("Rice Bowl", "Must Try Combos"): keep ids simple.
const sectionId = (name) => `section-${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

export default function RestaurantPage() {
  const { id } = useParams();
  const { location, campusError, reloadCampus } = useDeliveryLocation();
  const { needBy } = useNeedBy();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [vegOnly, setVegOnly] = useState(false);
  const tick = useTick(); // +1 every minute -> refetch

  const { squadQuery, squadKey } = useSquadQuery(); // in a squad: race the squad's earliest deadline
  const query = location ? `lat=${location.lat}&lng=${location.lng}${needByQuery(needBy)}${squadQuery}` : null;
  useEffect(() => {
    if (!query) return;
    let ignore = false;
    setError("");
    apiGet(`/api/restaurants/${encodeURIComponent(id)}?${query}`)
      .then((data) => !ignore && setDetail(data))
      .catch((err) => !ignore && setError(err.message));
    return () => {
      ignore = true;
    };
  }, [id, query, reloadKey, tick, squadKey]);

  // "Veg only" hides non-veg dishes, then drops any section left empty.
  const sections = useMemo(() => {
    if (!detail) return [];
    return detail.sections
      .map((section) => ({ ...section, items: vegOnly ? section.items.filter((i) => i.is_veg) : section.items }))
      .filter((section) => section.items.length > 0);
  }, [detail, vegOnly]);

  if (campusError) return <ErrorBox message={campusError} onRetry={reloadCampus} />;
  // A failed minute-refresh keeps the menu on screen; only a failed first load shows the error.
  if (error && detail?.restaurant.id !== id) {
    return (
      <div className="space-y-3">
        <BackLink />
        <ErrorBox message={error} onRetry={() => setReloadKey((k) => k + 1)} />
      </div>
    );
  }
  // Still loading (or still showing the previous restaurant's data).
  if (!detail || detail.restaurant.id !== id) return <SkeletonCards count={2} />;

  const r = detail.restaurant;

  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_260px] lg:gap-6">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <BackLink />
          <DataSourceBadge source={detail.data_source} />
        </div>

        <div className="mt-3">
          <DeadlineBar deadline={detail.deadline} squad={detail.squad_deadline} nowLabel={detail.now_label} />
        </div>
        {error && (
          <p className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">
            Couldn't refresh ({error}). Showing details from {detail.now_label}.
          </p>
        )}

        <header className="mt-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-stone-200 md:p-5">
          <div className="flex gap-4">
            <div
              className="grid h-20 w-20 shrink-0 place-items-center rounded-2xl bg-brand-50 text-5xl md:h-24 md:w-24"
              aria-hidden="true"
            >
              {r.emoji}
            </div>
            <div className="min-w-0">
              <h1 className="text-xl font-extrabold md:text-2xl">{r.name}</h1>
              <p className="text-sm text-stone-500">{r.cuisines.join(", ")}</p>
              <p className="text-sm text-stone-500">{[r.locality, formatKm(r.distance_km)].filter(Boolean).join(" · ")}</p>
              {r.pure_veg && (
                <span className="mt-1 inline-block rounded-md bg-green-50 px-1.5 py-0.5 text-xs font-bold text-ok-500 ring-1 ring-green-200">
                  🌱 Pure veg
                </span>
              )}
            </div>
          </div>

          <div className="mt-4 grid grid-cols-3 divide-x divide-stone-200 rounded-xl bg-stone-50 py-2 text-center">
            <Stat label={r.rating == null ? "no ratings yet" : `${formatCount(r.rating_count)} ratings`}>
              <RatingBadge rating={r.rating} />
            </Stat>
            <Stat label="delivery">{r.eta_label}</Stat>
            <Stat label="for two">{formatRupees(r.cost_for_two)}</Stat>
          </div>

          {r.is_open && <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-3" />}
          {r.is_open ? (
            r.offer && <p className="mt-3 text-sm font-semibold text-brand-600">🏷️ {r.offer}</p>
          ) : (
            <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm font-semibold text-late-500">
              Closed now{r.opens_at_label ? ` · opens at ${r.opens_at_label}` : ""}. You can still browse the menu.
            </p>
          )}
          {/* Swiggy coupons (live/replay): shown for information only, never applied by SquadSync.
              The backend sends coupons only when Swiggy has at least one. */}
          {detail.coupons && <p className="mt-2 text-sm text-stone-600">🎟️ {detail.coupons.message}</p>}
          {/* Mock restaurants have opening hours; Swiggy only says open or closed right now. */}
          {r.opens_at_label && r.closes_at_label && (
            <p className="mt-2 text-xs text-stone-500">
              Open {r.opens_at_label} – {r.closes_at_label}
            </p>
          )}

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <StartGroupButton restaurant={r} />
            {!r.pure_veg && <VegOnlySwitch checked={vegOnly} onChange={setVegOnly} />}
          </div>
        </header>

        {/* Section shortcuts stick just under the top bar while you scroll */}
        <nav
          className="sticky top-14 z-10 -mx-4 mt-2 flex gap-2 overflow-x-auto bg-stone-50/95 px-4 py-2 backdrop-blur [scrollbar-width:none] md:mx-0 md:px-0"
          aria-label="Menu sections"
        >
          {sections.map((section) => (
            <Chip
              key={section.name}
              onClick={() => document.getElementById(sectionId(section.name))?.scrollIntoView({ behavior: "smooth" })}
            >
              {section.name} · {section.items.length}
            </Chip>
          ))}
        </nav>

        {sections.map((section) => (
          <section
            key={section.name}
            id={sectionId(section.name)}
            className="mt-3 scroll-mt-32 rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200"
          >
            <h2 className="pt-4 text-lg font-bold">
              {section.name} <span className="text-sm font-medium text-stone-400">({section.items.length})</span>
            </h2>
            {section.items.map((item) => (
              <MenuItemRow key={item.id} item={item} restaurant={r} />
            ))}
            {section.more_on_swiggy > 0 && (
              <p className="border-t border-stone-100 py-3 text-sm text-stone-500">
                +{section.more_on_swiggy} more on Swiggy (it shares up to 10 dishes per section)
              </p>
            )}
          </section>
        ))}
        {detail.sections.length === 0 && (
          <p className="mt-3 rounded-2xl bg-white px-4 py-8 text-center text-sm text-stone-500 shadow-sm ring-1 ring-stone-200">
            {detail.data_source === "mock"
              ? "No dishes to show for this restaurant."
              : "Swiggy's menu for this restaurant isn't available right now (replay mode has only the menus recorded earlier)."}
          </p>
        )}
      </div>

      <aside className="hidden lg:block">
        <div className="sticky top-20 mt-8">
          <CartSidebar />
        </div>
      </aside>
    </div>
  );
}

/** Starts a squad cart here and opens the squad screen (with the code to share). */
function StartGroupButton({ restaurant }) {
  const { user } = useAuth();
  const { cart, startCart, askBeforeSwitching } = useCart();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function start() {
    if (!user) {
      navigate(`/login?next=${encodeURIComponent(`/restaurant/${restaurant.id}`)}`);
      return;
    }
    if (cart?.restaurant?.id === restaurant.id) {
      navigate("/squad"); // my cart here is already a squad (or becomes one when someone joins)
      return;
    }
    setBusy(true);
    setError("");
    try {
      await askBeforeSwitching(async (replace) => {
        await startCart(restaurant, "group", replace);
        navigate("/squad");
      }, `start a group order from ${restaurant.name}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const label = cart?.restaurant?.id === restaurant.id ? "👥 Invite your squad" : "👥 Start Group Order";
  return (
    <div>
      <button
        onClick={start}
        disabled={busy}
        className="rounded-xl border-2 border-brand-500 px-4 py-2 text-sm font-bold text-brand-600 hover:bg-brand-50 disabled:opacity-50"
      >
        {busy ? "Starting…" : label}
      </button>
      {error && (
        <p className="mt-1 text-xs font-semibold text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

function BackLink() {
  return (
    <Link to="/" className="text-sm font-semibold text-brand-600 hover:underline">
      ← All restaurants
    </Link>
  );
}

function Stat({ label, children }) {
  return (
    <div className="px-2">
      <div className="text-sm font-bold text-stone-800">{children}</div>
      <div className="text-xs text-stone-500">{label}</div>
    </div>
  );
}

function VegOnlySwitch({ checked, onChange }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex items-center gap-2 text-sm font-semibold text-stone-700"
    >
      <span className={`relative h-6 w-11 rounded-full transition-colors ${checked ? "bg-ok-500" : "bg-stone-300"}`}>
        <span
          className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${
            checked ? "left-[22px]" : "left-0.5"
          }`}
        />
      </span>
      Veg only
    </button>
  );
}
