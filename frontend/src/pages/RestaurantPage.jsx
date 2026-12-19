// One restaurant: name, photos of the place (mock data only: "Inside the outlet", "Kitchen", the
// signature dish), an info card (rating, cost, ETA, deadline badge, coupons, "Start Group Order",
// "Veg only"), and the menu by section with ADD buttons. A badge says where the data comes from. Refetched every minute, like the home page, so the
// badge follows the clock. lg (1024px+): the cart sidebar on the right.
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { apiGet } from "../api/client.js";
import { SHOW_SMALL_PRINT } from "../lib/smallPrint.js";
import CartSidebar, { useShowCartPanel } from "../components/cart/CartSidebar.jsx";
import { useVegOnly } from "../lib/useVegOnly.js";
import DeadlineBadge from "../components/discovery/DeadlineBadge.jsx";
import DeadlineBar from "../components/discovery/DeadlineBar.jsx";
import MenuItemRow from "../components/discovery/MenuItemRow.jsx";
import RatingBadge from "../components/discovery/RatingBadge.jsx";
import Chip from "../components/ui/Chip.jsx";
import FoodImage from "../components/ui/FoodImage.jsx";
import VegDot from "../components/ui/VegDot.jsx";
import DataSourceBadge from "../components/ui/DataSourceBadge.jsx";
import AreaNote from "../components/discovery/AreaNote.jsx";
import PickOwnBanner from "../components/lobby/PickOwnBanner.jsx";
import BudgetNote from "../components/cart/BudgetNote.jsx";
import EtaBreakdown from "../components/discovery/EtaBreakdown.jsx";
import { ErrorBox, SkeletonCards } from "../components/ui/LoadState.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { useCart, useDeliveryTarget, useSquadQuery } from "../context/CartContext.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { needByQuery, useNeedBy } from "../context/NeedByContext.jsx";
import { formatKm, formatRupees } from "../lib/format.js";
import { dishPhoto, placePhotos, restaurantPhoto } from "../lib/photos.js";
import { useCategories } from "../lib/useCategories.js";
import { useTick } from "../lib/useTick.js";

// Swiggy section names have spaces and symbols ("Rice Bowl", "Must Try Combos"): keep ids simple.
const sectionId = (name) => `section-${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

export default function RestaurantPage() {
  const { id } = useParams();
  const { campusError, reloadCampus } = useDeliveryLocation();
  const { location } = useDeliveryTarget(); // in a squad: the squad's spot, like the top bar says
  const { needBy } = useNeedBy();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [vegOnly, setVegOnly] = useVegOnly(); // shared with the home "Pure Veg" filter
  const showCartPanel = useShowCartPanel();
  const { cart } = useCart(); // C2: my budget warning when my cart is at this restaurant
  const tick = useTick(); // +1 every minute -> refetch
  const categories = useCategories();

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
  // The signature dish: the first bestseller (else the first dish), shown in the photo row.
  const allItems = detail.sections.flatMap((section) => section.items);
  const signature = allItems.find((item) => item.bestseller) ?? allItems[0];

  return (
    <div className={showCartPanel ? "lg:grid lg:grid-cols-[minmax(0,1fr)_280px] lg:gap-8" : ""}>
      <div className={showCartPanel ? "min-w-0 max-w-3xl" : "mx-auto min-w-0 max-w-4xl"}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <BackLink />
          <DataSourceBadge source={detail.data_source} />
        </div>

        <div className="mt-3">
          <AreaNote note={detail.area_note} />
          <PickOwnBanner restaurant={r} className="mb-3" />
          {cart?.restaurant?.id === r.id && <BudgetNote cart={cart} className="mb-3" />}
          <DeadlineBar deadline={detail.deadline} squad={detail.squad_deadline} nowLabel={detail.now_label} />
        </div>
        {error && (
          <p className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">
            Couldn't refresh ({error}). Showing details from {detail.now_label}.
          </p>
        )}

        <h1 className="mt-4 text-2xl font-extrabold tracking-tight md:text-3xl">{r.name}</h1>
        <PlaceGallery restaurant={r} signature={signature} categories={categories} />

        {/* Info card */}
        <section className="mt-4 rounded-3xl bg-gradient-to-b from-white to-stone-100 p-3 md:p-4">
          <div className="rounded-2xl border border-stone-100 bg-white p-4 shadow-sm">
            <p className="flex flex-wrap items-center gap-2 font-bold">
              <RatingBadge rating={r.rating} count={r.rating == null ? undefined : r.rating_count} />
              <span className="text-stone-400">•</span>
              {formatRupees(r.cost_for_two)} for two
              {r.pure_veg && (
                <span className="inline-flex items-center gap-1 text-sm font-semibold text-green-700">
                  <VegDot isVeg size={14} /> Pure veg
                </span>
              )}
            </p>
            <p className="mt-1 text-sm font-semibold text-brand-600">{r.cuisines.join(", ")}</p>
            <div className="mt-3 flex gap-3 text-sm">
              <div className="flex flex-col items-center pt-1.5" aria-hidden="true">
                <span className="h-2 w-2 rounded-full bg-stone-300" />
                <span className="w-px flex-1 bg-stone-300" />
                <span className="h-2 w-2 rounded-full bg-stone-300" />
              </div>
              <div className="space-y-2">
                <p>
                  <b>Outlet</b>{" "}
                  <span className="text-stone-500">{[r.locality, formatKm(r.distance_km)].filter(Boolean).join(" · ")}</span>
                </p>
                <p>
                  <b>{r.is_open ? r.eta_label : "Closed now"}</b>
                  {/* Mock restaurants have opening hours; Swiggy only says open or closed right now. */}
                  {r.opens_at_label && r.closes_at_label && (
                    <span className="text-stone-500">
                      {" "}
                      · open {r.opens_at_label} – {r.closes_at_label}
                    </span>
                  )}
                </p>
                {r.is_open && <EtaBreakdown breakdown={r.eta_breakdown} />}
              </div>
            </div>

            {r.is_open && <DeadlineBadge badge={r.badge} label={r.badge_label} className="mt-3" />}
            {r.is_open ? (
              r.offer && <p className="mt-3 text-sm font-semibold text-brand-600">🏷️ {r.offer}</p>
            ) : (
              <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm font-semibold text-late-500">
                😴 Closed now{r.opens_at_label ? ` · opens at ${r.opens_at_label}` : ""}. You can still browse the menu.
              </p>
            )}
            {/* Swiggy coupons (live/replay): shown for information only, never applied by SquadSync.
                The backend sends coupons only when Swiggy has at least one. */}
            {detail.coupons && <p className="mt-2 text-sm text-stone-600">🎟️ {detail.coupons.message}</p>}

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-4">
              <StartGroupButton restaurant={r} />
              {!r.pure_veg && <VegOnlySwitch checked={vegOnly} onChange={setVegOnly} />}
            </div>
          </div>
        </section>

        <h2 className="mt-6 text-center text-xs font-semibold tracking-[0.3em] text-stone-500 uppercase">— Menu —</h2>

        {/* Section shortcuts stick just under the top bar while you scroll */}
        <nav
          className="no-scrollbar sticky top-16 z-10 -mx-4 mt-2 flex gap-2 overflow-x-auto bg-stone-50/95 px-4 py-2 backdrop-blur md:top-20 md:mx-0 md:px-0"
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
            className="mt-3 scroll-mt-36 rounded-2xl bg-white px-4 shadow-sm ring-1 ring-stone-200"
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
        {SHOW_SMALL_PRINT && detail.sections.length > 0 && (
          <p className="mt-2 text-xs text-stone-400">
            Dish photos are illustrative: our own Wikimedia Commons photos of each food type (see IMAGE_CREDITS.md),
            not this restaurant's dishes.
          </p>
        )}
        {detail.sections.length === 0 && (
          <p className="mt-3 rounded-2xl bg-white px-4 py-8 text-center text-sm text-stone-500 shadow-sm ring-1 ring-stone-200">
            {detail.data_source === "mock"
              ? "No dishes to show for this restaurant."
              : "Swiggy's menu for this restaurant isn't available right now (replay mode has only the menus recorded earlier)."}
          </p>
        )}
      </div>

      {showCartPanel && (
        <aside className="hidden lg:block">
          <div className="sticky top-24 mt-8">
            <CartSidebar />
          </div>
        </aside>
      )}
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

// Photos of the place (inside + kitchen) so people can judge it, plus the signature dish.
// Mock restaurants only have place photos; a Swiggy restaurant shows just its category photo
// (never Swiggy's images), and nothing at all if it has neither.
function PlaceGallery({ restaurant: r, signature, categories }) {
  const places = placePhotos(r);
  const tiles = places.map((p) => ({ ...p, emoji: r.emoji }));
  const signatureSrc = signature ? dishPhoto(signature, r, categories) : null;
  if (signatureSrc) tiles.push({ src: signatureSrc, label: `Signature: ${signature.name}`, emoji: signature.emoji });
  if (tiles.length === 0) {
    const cover = restaurantPhoto(r, categories);
    if (!cover) return null;
    tiles.push({ src: cover, label: r.cuisines.join(", "), emoji: r.emoji });
  }
  return (
    <section className="mt-4">
      <div className="no-scrollbar flex snap-x gap-3 overflow-x-auto">
        {tiles.map((t, i) => (
          <figure
            key={t.src}
            className={`relative shrink-0 snap-start overflow-hidden rounded-2xl ${i === 0 ? "w-72 md:w-96" : "w-56 md:w-64"}`}
          >
            <FoodImage src={t.src} emoji={t.emoji} alt={t.label} seed={t.src} className="h-44 w-full md:h-56" />
            <figcaption className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent px-3 pt-6 pb-2 text-sm font-semibold text-white">
              {t.label}
            </figcaption>
          </figure>
        ))}
      </div>
      {SHOW_SMALL_PRINT && <p className="mt-1 text-xs text-stone-400">Illustrative photos (Wikimedia Commons, see IMAGE_CREDITS.md).</p>}
    </section>
  );
}
