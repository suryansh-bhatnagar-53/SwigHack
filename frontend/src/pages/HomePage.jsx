// Home: "Need it by" bar → "What's on your mind?" food categories → top restaurants → filter pills
// + the photo-card grid of every restaurant near the chosen location.
// lg (1024px+): the squad/cart panel on the right (components/cart/CartSidebar.jsx), only while I have
// a cart or squad; otherwise the restaurants use the whole width.
// The list is refetched every minute so badges and open/closed follow the server clock.
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router";
import { apiGet } from "../api/client.js";
import { SHOW_SMALL_PRINT } from "../lib/smallPrint.js";
import CartSidebar, { useShowCartPanel } from "../components/cart/CartSidebar.jsx";
import { CloseIcon, PinIcon } from "../components/ui/Icons.jsx";
import DeadlineBar, { countBadges } from "../components/discovery/DeadlineBar.jsx";
import { Carousel, EmptyState, RestaurantExplorer } from "../components/discovery/Explorer.jsx";
import RestaurantCard from "../components/discovery/RestaurantCard.jsx";
import DataSourceBadge from "../components/ui/DataSourceBadge.jsx";
import PickOwnBanner from "../components/lobby/PickOwnBanner.jsx";
import AreaNote from "../components/discovery/AreaNote.jsx";
import FoodImage from "../components/ui/FoodImage.jsx";
import { ErrorBox } from "../components/ui/LoadState.jsx";
import { squadSpotPage, useDeliveryTarget, useSquadQuery } from "../context/CartContext.jsx";
import { useDeliveryLocation } from "../context/LocationContext.jsx";
import { needByQuery, useNeedBy } from "../context/NeedByContext.jsx";
import { useCategories } from "../lib/useCategories.js";
import { categoryPhoto, restaurantPhotosInOrder, visibleCategories } from "../lib/photos.js";
import { useTick } from "../lib/useTick.js";
import { useVegOnly } from "../lib/useVegOnly.js";

/**
 * Fetches /api/restaurants for the chosen location + deadline (+ squad), and again every minute.
 * `extra` adds query parameters (the category page sends &category=ID).
 * Returns { data, error, retry }: data is only the answer to the CURRENT question.
 */
export function useRestaurantList(extra = "") {
  const { location } = useDeliveryTarget(); // in a squad: the squad's spot, like the top bar says
  const { needBy } = useNeedBy();
  const { squadQuery, squadKey } = useSquadQuery();
  const [result, setResult] = useState(null); // { query, data }: the last answer and what we asked
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0); // bump to fetch again ("Try again")
  const tick = useTick(); // +1 every minute -> refetch

  const query = location ? `lat=${location.lat}&lng=${location.lng}${needByQuery(needBy)}${squadQuery}${extra}` : null;
  useEffect(() => {
    if (!query) return;
    let ignore = false; // if the question changes mid-request, drop the old answer
    setError("");
    apiGet(`/api/restaurants?${query}`)
      .then((data) => !ignore && setResult({ query, data }))
      .catch((err) => !ignore && setError(err.message));
    return () => {
      ignore = true;
    };
  }, [query, reloadKey, tick, squadKey]);

  // A minute-refresh keeps the old list on screen (no skeleton flash); a new location or
  // deadline shows the skeleton until its answer arrives.
  const data = result?.query === query ? result.data : null;
  return { data, error, retry: () => setReloadKey((k) => k + 1) };
}

export default function HomePage() {
  const { location, setLocation, campusError, reloadCampus, openPicker } = useDeliveryLocation();
  const { location: target, squad } = useDeliveryTarget(); // where the list is for (the squad's spot in a squad)
  const { openNeedByPicker } = useNeedBy();
  const { data, error, retry } = useRestaurantList();
  const categories = useCategories();
  const [showLate, setShowLate] = useState(false); // 🔴 restaurants are hidden until asked for
  const showCartPanel = useShowCartPanel();
  const [vegOnly] = useVegOnly(); // the "Pure Veg" filter: the top row follows it too

  const restaurants = data?.restaurants;
  // The counts follow the top bar's VEG switch, like the list below.
  const counts = useMemo(
    () => countBadges((restaurants ?? []).filter((r) => !vegOnly || r.pure_veg)),
    [restaurants, vegOnly],
  );
  // "Top restaurants": open, make the deadline (if any), veg if I chose veg, best rated first.
  const top = useMemo(
    () =>
      (restaurants ?? [])
        .filter((r) => r.is_open && r.badge !== "late" && (!vegOnly || r.pure_veg))
        .sort((a, b) => (b.rating ?? 0) - (a.rating ?? 0))
        .slice(0, 8),
    [restaurants, vegOnly],
  );
  const topPhotos = restaurantPhotosInOrder(top, categories); // neighbours in the row look different

  if (campusError) return <ErrorBox message={campusError} onRetry={reloadCampus} />;

  return (
    <div className={showCartPanel ? "lg:grid lg:grid-cols-[minmax(0,1fr)_280px] lg:gap-8" : ""}>
      <div className="min-w-0">
        {location?.note && (
          <div className="mb-3 flex items-start gap-2 rounded-xl bg-sky-50 px-3 py-2 text-sm text-sky-800">
            <PinIcon className="mt-0.5 h-4 w-4 shrink-0" />
            <p className="flex-1">{location.note}</p>
            <button onClick={() => setLocation({ ...location, note: "" })} className="font-semibold" aria-label="Dismiss">
              <CloseIcon className="h-4 w-4" />
            </button>
          </div>
        )}

        <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1">
          <h1 className="text-2xl font-extrabold tracking-tight md:text-3xl">What's the squad craving?</h1>
          {data && <DataSourceBadge source={data.data_source} />}
        </div>
        <AreaNote note={data?.area_note} />
        <PickOwnBanner className="mb-3" />

        <DeadlineBar
          deadline={data?.deadline}
          squad={data?.squad_deadline}
          nowLabel={data?.now_label}
          counts={data ? counts : null}
          showLate={showLate}
          onToggleLate={() => setShowLate(!showLate)}
        />
        {/* A minute-refresh failed: keep showing the last list, but say it may be out of date. */}
        {data && error && (
          <p className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">
            Couldn't refresh ({error}). Showing the list from {data.now_label}.
          </p>
        )}

        {categories.length > 0 && (
          <Carousel title="What's on your mind?">
            {visibleCategories(categories, vegOnly).map((c) => (
              <Link key={c.id} to={`/category/${c.id}`} className="group flex w-28 shrink-0 flex-col items-center md:w-36">
                <FoodImage
                  src={categoryPhoto(c, vegOnly)}
                  emoji="🍽️"
                  alt={c.name}
                  seed={c.id}
                  emojiSize="text-4xl"
                  className="h-24 w-24 rounded-full shadow-md ring-4 ring-white transition group-hover:scale-105 md:h-32 md:w-32"
                />
                <span className="mt-2 text-center font-medium text-stone-700 group-hover:text-brand-600">{c.name}</span>
              </Link>
            ))}
          </Carousel>
        )}

        {top.length > 0 && (
          <Carousel title={data.deadline ? "Top picks that make your deadline" : "Top restaurants near you"}>
            {top.map((r) => (
              <RestaurantCard key={r.id} restaurant={r} photo={topPhotos.get(r.id)} className="w-[280px] shrink-0 md:w-[320px]" />
            ))}
          </Carousel>
        )}

        <div className="mt-8">
          <RestaurantExplorer
            restaurants={restaurants ?? null}
            error={error}
            onRetry={retry}
            deadline={data?.deadline}
            showLate={showLate}
            setShowLate={setShowLate}
            onChangeDeadline={openNeedByPicker}
            emptyState={
              <EmptyState emoji="🗺️" title={`No restaurants deliver to ${target?.label} yet`}>
                {squad ? (
                  <Link to={squadSpotPage(squad)} className="font-semibold text-brand-600 hover:underline">
                    See the squad's delivery spot
                  </Link>
                ) : (
                  <button onClick={openPicker} className="font-semibold text-brand-600 hover:underline">
                    Try another spot
                  </button>
                )}
              </EmptyState>
            }
          />
        </div>
        {SHOW_SMALL_PRINT && (
          <p className="mt-6 text-xs text-stone-400">
            Illustrative photos (our own Wikimedia Commons files, see IMAGE_CREDITS.md), not the restaurants' own.
          </p>
        )}
      </div>

      {showCartPanel && (
        <aside className="hidden lg:block">
          <div className="sticky top-24">
            <CartSidebar />
          </div>
        </aside>
      )}
    </div>
  );
}
